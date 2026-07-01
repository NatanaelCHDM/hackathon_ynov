# 📊 Rapport de qualité des données — Projet TechCorp

_Généré automatiquement par `scripts/data_analysis_cleaning.py`._

## Dataset : `medical_dataset`
- Source : `medical_dataset`

### Volume
- Enregistrements bruts lus : **256916**
- Enregistrements non reconnus (schéma inconnu) : **0**
- Paires valides extraites : **246524**
- Enregistrements finaux après nettoyage : **246524** (96.0% des données brutes)

### Schémas détectés
- `Description+Patient/Doctor` : 256916 exemples

### Anomalies identifiées
- Doublons exacts supprimés : **10378**
- Entrées vides/incomplètes supprimées : **0**
- Entrées trop courtes (< 3 mots) supprimées : **0**
- Entrées anormalement longues (> 8000 caractères) supprimées : **14**
- Problèmes d'encodage détectés (caractères `�`) : **1**
- Enregistrements contenant des données à caractère personnel potentielles : **4023**
  - Détail : email: 2351, telephone_potentiel: 1828, carte_bancaire_potentielle: 17

### Statistiques de longueur (caractères)
| | min | médiane | moyenne | max |
|---|---|---|---|---|
| instruction | 3 | 415.0 | 498.0 | 7787 |
| response | 2 | 468.0 | 527.3 | 6518 |

### Verdict d'exploitabilité
🟢 **Exploitable** — la majorité des données brutes est valide après nettoyage.

---

## Recommandations générales
1. Revalider manuellement un échantillon aléatoire (≈30 exemples) par dataset avant tout entraînement.
2. Ne jamais réintégrer les enregistrements flaggés PII sans anonymisation confirmée (RGPD).
3. Conserver ce rapport à jour à chaque re-génération du dataset nettoyé (traçabilité pour l'équipe IA/CYBER).
4. Pour le dataset médical : rappeler qu'il reste **expérimental**, non destiné à la production.
