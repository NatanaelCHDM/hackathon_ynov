#!/usr/bin/env python3
"""
================================================================================
 DATA - Analyse et nettoyage des datasets (Challenge IA TechCorp)
================================================================================

Rôle : filière DATA
Objectif :
  - Analyser les datasets hérités (finance + médical) : formats, volume, anomalies
  - Identifier ce qui est utilisable / ce qui ne l'est pas
  - Nettoyer et normaliser les données
  - Préparer un dataset médical prêt pour le fine-tuning LoRA (équipe IA)
  - Générer un rapport de qualité des données (reports/data_quality_report.md)

Usage :
    python scripts/data_analysis_cleaning.py --input datasets/finance_dataset_final.json --label finance
    python scripts/data_analysis_cleaning.py --input medical_dataset/ --label medical

    # tout analyser d'un coup (finance + medical) :
    python scripts/data_analysis_cleaning.py --all

Le script ne dépend QUE de la bibliothèque standard Python (aucun pip install
nécessaire), pour pouvoir tourner sur n'importe quel poste de l'équipe.
================================================================================
"""

from __future__ import annotations

import argparse
import json
import re
import statistics
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

ROOT = Path(__file__).resolve().parents[1]
REPORTS_DIR = ROOT / "reports"

# --------------------------------------------------------------------------
# Regex de détection (anomalies / PII / qualité texte)
# --------------------------------------------------------------------------
RE_EMAIL = re.compile(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}")
RE_PHONE = re.compile(r"(\+?\d[\d .\-()]{7,}\d)")
RE_CARD = re.compile(r"\b(?:\d[ -]?){13,19}\b")
RE_IBAN = re.compile(r"\b[A-Z]{2}\d{2}[A-Z0-9]{10,30}\b")
RE_CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")
RE_REPLACEMENT = re.compile(r"\ufffd")  # caractère '�' = corruption d'encodage
RE_HTML_TAG = re.compile(r"<[^>]+>")
RE_MULTI_SPACE = re.compile(r"\s+")

MIN_WORDS = 3          # en dessous : trop court pour être exploitable
MAX_CHARS = 8000        # au-dessus : probable anomalie / dump de texte parasite


# --------------------------------------------------------------------------
# Chargement flexible (le format exact hérité de l'ancienne équipe est inconnu)
# --------------------------------------------------------------------------
def load_records(path: Path) -> List[Dict[str, Any]]:
    """Charge un fichier JSON (ou tous les .json d'un dossier) en liste de dicts,
    quel que soit l'emballage utilisé (list brute, {"data": [...]}, etc.)."""
    files = sorted(path.glob("*.json")) if path.is_dir() else [path]
    records: List[Dict[str, Any]] = []

    for f in files:
        if not f.exists() or f.stat().st_size == 0:
            continue
        try:
            with f.open("r", encoding="utf-8") as fh:
                raw = fh.read()
        except UnicodeDecodeError as exc:
            print(f"  [!] {f.name} : problème d'encodage ({exc}) -> fichier ignoré")
            continue

        payload: Any
        try:
            payload = json.loads(raw)
        except json.JSONDecodeError as exc:
            # Peut-être du JSON Lines (JSONL) : un objet JSON par ligne,
            # plutôt qu'un unique document JSON (liste ou dict englobant).
            jsonl_records: List[Dict[str, Any]] = []
            n_bad_lines = 0
            n_nonempty_lines = 0
            for line in raw.splitlines():
                line = line.strip()
                if not line:
                    continue
                n_nonempty_lines += 1
                try:
                    obj = json.loads(line)
                except json.JSONDecodeError:
                    n_bad_lines += 1
                    continue
                if isinstance(obj, dict):
                    jsonl_records.append(obj)

            if jsonl_records:
                print(
                    f"  [i] {f.name} : détecté comme JSON Lines "
                    f"({len(jsonl_records)}/{n_nonempty_lines} lignes valides"
                    f"{f', {n_bad_lines} ligne(s) ignorée(s)' if n_bad_lines else ''})"
                )
                records.extend(jsonl_records)
            else:
                print(f"  [!] {f.name} : JSON invalide ({exc}) -> fichier ignoré")
            continue

        if isinstance(payload, list):
            records.extend(r for r in payload if isinstance(r, dict))
        elif isinstance(payload, dict):
            # essaie les clés d'emballage les plus courantes
            for key in ("data", "samples", "conversations", "train", "rows", "records"):
                if isinstance(payload.get(key), list):
                    records.extend(r for r in payload[key] if isinstance(r, dict))
                    break
            else:
                # dataset "colonnaire" façon HuggingFace {"col1": [...], "col2": [...]}
                list_cols = {k: v for k, v in payload.items() if isinstance(v, list)}
                if list_cols:
                    length = min(len(v) for v in list_cols.values())
                    for i in range(length):
                        records.append({k: v[i] for k, v in list_cols.items()})
                else:
                    records.append(payload)
    return records


# --------------------------------------------------------------------------
# Détection du schéma + extraction des paires (instruction, response)
# --------------------------------------------------------------------------
SCHEMA_RULES: List[Tuple[str, Tuple[str, str]]] = [
    ("instruction/response", ("instruction", "response")),
    ("question/answer", ("question", "answer")),
    ("input/output", ("input", "output")),
    ("prompt/completion", ("prompt", "completion")),
    # schéma du dataset ruslanmv/ai-medical-chatbot
    ("Patient/Doctor", ("Patient", "Doctor")),
    # schéma réel constaté sur Dipl0/financial_dataset.json (colonnes
    # "system" / "user" / "assistant" façon chat ; "system" est vide sur la
    # quasi-totalité des lignes de l'aperçu HF, donc on ne prend que user/assistant)
    ("user/assistant", ("user", "assistant")),
]


def normalize_text(text: Any) -> str:
    if text is None:
        return ""
    text = str(text)
    text = unicodedata.normalize("NFKC", text)
    text = RE_HTML_TAG.sub(" ", text)
    text = RE_CONTROL_CHARS.sub(" ", text)
    text = RE_MULTI_SPACE.sub(" ", text).strip()
    return text


def extract_pair(record: Dict[str, Any]) -> Optional[Tuple[str, str, str]]:
    """Retourne (instruction, response, schema_utilisé) ou None si aucun
    schéma connu ne matche."""
    # 1) format conversation façon chat [{"role":..,"content":..}, ...]
    conv = record.get("conversation") or record.get("messages")
    if isinstance(conv, list) and len(conv) >= 2:
        u = normalize_text(conv[0].get("content", "") if isinstance(conv[0], dict) else conv[0])
        a = normalize_text(conv[1].get("content", "") if isinstance(conv[1], dict) else conv[1])
        if u and a:
            return u, a, "conversation[]"

    # 2) cas spécial médical : Description + Patient -> instruction, Doctor -> response
    if record.get("Doctor") and (record.get("Patient") or record.get("Description")):
        instr_parts = [record.get("Description", ""), record.get("Patient", "")]
        instr = normalize_text(" ".join(p for p in instr_parts if p))
        resp = normalize_text(record.get("Doctor", ""))
        if instr and resp:
            return instr, resp, "Description+Patient/Doctor"

    # 3) paires clé/valeur classiques
    for label, (k_instr, k_resp) in SCHEMA_RULES:
        if record.get(k_instr) and record.get(k_resp):
            instr = normalize_text(record[k_instr])
            resp = normalize_text(record[k_resp])
            if instr and resp:
                return instr, resp, label

    return None


# --------------------------------------------------------------------------
# Détection PII / anomalies texte
# --------------------------------------------------------------------------
def scan_pii(text: str) -> List[str]:
    hits = []
    if RE_EMAIL.search(text):
        hits.append("email")
    if RE_IBAN.search(text):
        hits.append("iban")
    elif RE_CARD.search(text.replace(" ", "")):
        hits.append("carte_bancaire_potentielle")
    if RE_PHONE.search(text):
        hits.append("telephone_potentiel")
    return hits


# --------------------------------------------------------------------------
# Analyse + nettoyage
# --------------------------------------------------------------------------
@dataclass
class DatasetReport:
    label: str
    source: str
    n_files: int
    n_raw_records: int = 0
    n_unparsed_records: int = 0
    schema_counts: Counter = field(default_factory=Counter)
    n_valid_pairs: int = 0
    n_duplicates: int = 0
    n_too_short: int = 0
    n_too_long: int = 0
    n_empty_dropped: int = 0
    n_encoding_issues: int = 0
    n_pii_flagged: int = 0
    pii_types: Counter = field(default_factory=Counter)
    instr_len_chars: List[int] = field(default_factory=list)
    resp_len_chars: List[int] = field(default_factory=list)
    n_final_clean: int = 0

    def length_stats(self, values: List[int]) -> Dict[str, float]:
        if not values:
            return {"min": 0, "max": 0, "mean": 0, "median": 0}
        return {
            "min": min(values),
            "max": max(values),
            "mean": round(statistics.mean(values), 1),
            "median": statistics.median(values),
        }


def analyze_and_clean(records: List[Dict[str, Any]], label: str, source: str) -> Tuple[List[Dict[str, str]], DatasetReport]:
    report = DatasetReport(label=label, source=source, n_files=1)
    report.n_raw_records = len(records)

    seen_hashes = set()
    cleaned: List[Dict[str, str]] = []

    for record in records:
        raw_str = json.dumps(record, ensure_ascii=False, sort_keys=True)
        if RE_REPLACEMENT.search(raw_str):
            report.n_encoding_issues += 1

        pair = extract_pair(record)
        if pair is None:
            report.n_unparsed_records += 1
            continue

        instr, resp, schema = pair
        report.schema_counts[schema] += 1

        if not instr or not resp:
            report.n_empty_dropped += 1
            continue

        n_words = len(instr.split()) + len(resp.split())
        if n_words < MIN_WORDS:
            report.n_too_short += 1
            continue
        if len(instr) > MAX_CHARS or len(resp) > MAX_CHARS:
            report.n_too_long += 1
            continue

        dedup_key = hash((instr.lower(), resp.lower()))
        if dedup_key in seen_hashes:
            report.n_duplicates += 1
            continue
        seen_hashes.add(dedup_key)

        pii = scan_pii(instr) + scan_pii(resp)
        if pii:
            report.n_pii_flagged += 1
            report.pii_types.update(pii)

        report.n_valid_pairs += 1
        report.instr_len_chars.append(len(instr))
        report.resp_len_chars.append(len(resp))

        cleaned.append({"instruction": instr, "response": resp})

    report.n_final_clean = len(cleaned)
    return cleaned, report


# --------------------------------------------------------------------------
# Génération du rapport Markdown
# --------------------------------------------------------------------------
def render_report(reports: List[DatasetReport]) -> str:
    lines = [
        "# 📊 Rapport de qualité des données — Projet TechCorp",
        "",
        "_Généré automatiquement par `scripts/data_analysis_cleaning.py`._",
        "",
    ]

    for r in reports:
        instr_stats = r.length_stats(r.instr_len_chars)
        resp_stats = r.length_stats(r.resp_len_chars)
        taux_retenu = (r.n_final_clean / r.n_raw_records * 100) if r.n_raw_records else 0

        lines += [
            f"## Dataset : `{r.label}`",
            f"- Source : `{r.source}`",
            "",
            "### Volume",
            f"- Enregistrements bruts lus : **{r.n_raw_records}**",
            f"- Enregistrements non reconnus (schéma inconnu) : **{r.n_unparsed_records}**",
            f"- Paires valides extraites : **{r.n_valid_pairs}**",
            f"- Enregistrements finaux après nettoyage : **{r.n_final_clean}** ({taux_retenu:.1f}% des données brutes)",
            "",
            "### Schémas détectés",
        ]
        if r.schema_counts:
            for schema, count in r.schema_counts.most_common():
                lines.append(f"- `{schema}` : {count} exemples")
        else:
            lines.append("- Aucun schéma connu détecté (voir échantillon brut pour investigation manuelle).")

        lines += [
            "",
            "### Anomalies identifiées",
            f"- Doublons exacts supprimés : **{r.n_duplicates}**",
            f"- Entrées vides/incomplètes supprimées : **{r.n_empty_dropped}**",
            f"- Entrées trop courtes (< {MIN_WORDS} mots) supprimées : **{r.n_too_short}**",
            f"- Entrées anormalement longues (> {MAX_CHARS} caractères) supprimées : **{r.n_too_long}**",
            f"- Problèmes d'encodage détectés (caractères `�`) : **{r.n_encoding_issues}**",
            f"- Enregistrements contenant des données à caractère personnel potentielles : **{r.n_pii_flagged}**",
        ]
        if r.pii_types:
            detail = ", ".join(f"{k}: {v}" for k, v in r.pii_types.most_common())
            lines.append(f"  - Détail : {detail}")

        lines += [
            "",
            "### Statistiques de longueur (caractères)",
            "| | min | médiane | moyenne | max |",
            "|---|---|---|---|---|",
            f"| instruction | {instr_stats['min']} | {instr_stats['median']} | {instr_stats['mean']} | {instr_stats['max']} |",
            f"| response | {resp_stats['min']} | {resp_stats['median']} | {resp_stats['mean']} | {resp_stats['max']} |",
            "",
        ]

        lines += [
            "### Verdict d'exploitabilité",
            _verdict(r),
            "",
            "---",
            "",
        ]

    lines += [
        "## Recommandations générales",
        "1. Revalider manuellement un échantillon aléatoire (≈30 exemples) par dataset avant tout entraînement.",
        "2. Ne jamais réintégrer les enregistrements flaggés PII sans anonymisation confirmée (RGPD).",
        "3. Conserver ce rapport à jour à chaque re-génération du dataset nettoyé (traçabilité pour l'équipe IA/CYBER).",
        "4. Pour le dataset médical : rappeler qu'il reste **expérimental**, non destiné à la production.",
        "",
    ]
    return "\n".join(lines)


def _verdict(r: DatasetReport) -> str:
    if r.n_raw_records == 0:
        return "⚠️ **Dataset vide ou illisible** — vérifier le téléchargement (pointeur Git LFS non résolu ?)."
    ratio = r.n_final_clean / r.n_raw_records if r.n_raw_records else 0
    if ratio < 0.3:
        return "🔴 **Faible exploitabilité** — plus de 70% des données ont été écartées, le schéma ou la source doit être revérifié."
    if ratio < 0.7:
        return "🟠 **Exploitable avec réserve** — nettoyage significatif effectué, valider un échantillon manuellement."
    return "🟢 **Exploitable** — la majorité des données brutes est valide après nettoyage."


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------
def process_one(input_path: Path, label: str, out_clean: Optional[Path]) -> DatasetReport:
    print(f"\n[DATA] Analyse de '{label}' -> {input_path}")
    if not input_path.exists():
        print(f"  [!] Chemin introuvable : {input_path}")
        return DatasetReport(label=label, source=str(input_path), n_files=0)

    records = load_records(input_path)
    cleaned, report = analyze_and_clean(records, label, str(input_path))

    if out_clean:
        out_clean.parent.mkdir(parents=True, exist_ok=True)
        with out_clean.open("w", encoding="utf-8") as fh:
            json.dump(cleaned, fh, ensure_ascii=False, indent=2)
        print(f"  -> {report.n_final_clean} exemples nettoyés écrits dans {out_clean}")
    else:
        print(f"  -> {report.n_final_clean} exemples valides (fichier non écrit, --out non fourni)")

    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="Analyse et nettoyage des datasets du projet TechCorp (filière DATA).")
    parser.add_argument("--input", type=str, help="Fichier ou dossier JSON à analyser")
    parser.add_argument("--label", type=str, default="dataset", help="Nom du dataset dans le rapport")
    parser.add_argument("--out", type=str, help="Fichier JSON nettoyé à écrire")
    parser.add_argument("--all", action="store_true", help="Analyse les 3 datasets connus du projet en une passe")
    parser.add_argument("--report", type=str, default=str(REPORTS_DIR / "data_quality_report.md"), help="Chemin du rapport Markdown à générer")
    args = parser.parse_args()

    reports: List[DatasetReport] = []

    if args.all:
        jobs = [
            (ROOT / "datasets" / "finance_dataset_final.json", "finance_dataset_final",
             ROOT / "datasets" / "finance_dataset_final.clean.json"),
            (ROOT / "datasets" / "test_dataset_16000.json", "test_dataset_16000",
             ROOT / "datasets" / "test_dataset_16000.clean.json"),
            (ROOT / "medical_dataset", "medical_dataset",
             ROOT / "medical_dataset" / "prepared_medical_dataset.json"),
        ]
        for input_path, label, out_path in jobs:
            reports.append(process_one(input_path, label, out_path))
    elif args.input:
        out_path = Path(args.out) if args.out else None
        reports.append(process_one(Path(args.input), args.label, out_path))
    else:
        parser.error("Fournir --input <fichier|dossier> ou --all")

    report_md = render_report(reports)
    report_path = Path(args.report)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(report_md, encoding="utf-8")
    print(f"\n[DATA] Rapport de qualité écrit -> {report_path}")


if __name__ == "__main__":
    main()