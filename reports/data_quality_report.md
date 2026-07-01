# 📊 Rapport de qualité des données — Projet TechCorp

_Généré automatiquement par `scripts/data_analysis_cleaning.py`._

## Dataset : `finance_dataset_final`
- Source : `/home/owen/ENTERPRISE/mich/challengeIA/hackathon_ynov/datasets/finance_dataset_final.json`

### Volume
- Enregistrements bruts lus : **518185**
- Enregistrements non reconnus (schéma inconnu) : **3503**
- Paires valides extraites : **493520**
- Enregistrements finaux après nettoyage : **493520** (95.2% des données brutes)

### Schémas détectés
- `user/assistant` : 514682 exemples

### Anomalies identifiées
- Doublons exacts supprimés : **5714**
- Entrées vides/incomplètes supprimées : **0**
- Entrées trop courtes (< 3 mots) supprimées : **10859**
- Entrées anormalement longues (> 8000 caractères) supprimées : **4589**
- Problèmes d'encodage détectés (caractères `�`) : **33**
- Enregistrements contenant des données à caractère personnel potentielles : **47377**
  - Détail : telephone_potentiel: 63908, email: 12673, iban: 5462, carte_bancaire_potentielle: 4995

### Statistiques de longueur (caractères)
| | min | médiane | moyenne | max |
|---|---|---|---|---|
| instruction | 1 | 142.0 | 389.2 | 7998 |
| response | 1 | 77.0 | 376.2 | 7998 |

### Verdict d'exploitabilité
🟢 **Exploitable** — la majorité des données brutes est valide après nettoyage.

---

## Dataset : `test_dataset_16000`
- Source : `/home/owen/ENTERPRISE/mich/challengeIA/hackathon_ynov/datasets/test_dataset_16000.json`

### Volume
- Enregistrements bruts lus : **0**
- Enregistrements non reconnus (schéma inconnu) : **0**
- Paires valides extraites : **0**
- Enregistrements finaux après nettoyage : **0** (0.0% des données brutes)

### Schémas détectés
- Aucun schéma connu détecté (voir échantillon brut pour investigation manuelle).

### Anomalies identifiées
- Doublons exacts supprimés : **0**
- Entrées vides/incomplètes supprimées : **0**
- Entrées trop courtes (< 3 mots) supprimées : **0**
- Entrées anormalement longues (> 8000 caractères) supprimées : **0**
- Problèmes d'encodage détectés (caractères `�`) : **0**
- Enregistrements contenant des données à caractère personnel potentielles : **0**

### Statistiques de longueur (caractères)
| | min | médiane | moyenne | max |
|---|---|---|---|---|
| instruction | 0 | 0 | 0 | 0 |
| response | 0 | 0 | 0 | 0 |

### Verdict d'exploitabilité
⚠️ **Dataset vide ou illisible** — vérifier le téléchargement (pointeur Git LFS non résolu ?).

---

## Dataset : `medical_dataset`
- Source : `/home/owen/ENTERPRISE/mich/challengeIA/hackathon_ynov/medical_dataset`

### Volume
- Enregistrements bruts lus : **0**
- Enregistrements non reconnus (schéma inconnu) : **0**
- Paires valides extraites : **0**
- Enregistrements finaux après nettoyage : **0** (0.0% des données brutes)

### Schémas détectés
- Aucun schéma connu détecté (voir échantillon brut pour investigation manuelle).

### Anomalies identifiées
- Doublons exacts supprimés : **0**
- Entrées vides/incomplètes supprimées : **0**
- Entrées trop courtes (< 3 mots) supprimées : **0**
- Entrées anormalement longues (> 8000 caractères) supprimées : **0**
- Problèmes d'encodage détectés (caractères `�`) : **0**
- Enregistrements contenant des données à caractère personnel potentielles : **0**

### Statistiques de longueur (caractères)
| | min | médiane | moyenne | max |
|---|---|---|---|---|
| instruction | 0 | 0 | 0 | 0 |
| response | 0 | 0 | 0 | 0 |

### Verdict d'exploitabilité
⚠️ **Dataset vide ou illisible** — vérifier le téléchargement (pointeur Git LFS non résolu ?).

---

## Recommandations générales
1. Revalider manuellement un échantillon aléatoire (≈30 exemples) par dataset avant tout entraînement.
2. Ne jamais réintégrer les enregistrements flaggés PII sans anonymisation confirmée (RGPD).
3. Conserver ce rapport à jour à chaque re-génération du dataset nettoyé (traçabilité pour l'équipe IA/CYBER).
4. Pour le dataset médical : rappeler qu'il reste **expérimental**, non destiné à la production.
