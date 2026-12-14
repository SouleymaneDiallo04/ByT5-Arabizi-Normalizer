# Feuille de route

## Données

- [x] Extraction de `DrIAmed/darija-youtube-dataset` (2 706 lignes)
- [x] Extraction de `MBZUAI-Paris/DODa-10K` (10 000 lignes)
- [x] Extraction de `OiQ/daa-pairs` (112 814 lignes)
- [x] Extraction de `Haitam03/doda_synthetic` (64 260 lignes)
- [x] Extraction de `atlasia/DODa-audio-dataset-V3` (11 517 lignes, sans script)
- [x] Rédaction de la carte du dataset Hugging Face
- [x] Fusion et nettoyage (`merge_all.py`) : 196 770 lignes conservées
- [x] Publication du corpus nettoyé sur Hugging Face
- [x] Jeu de test et découpage sans fuite (`make_splits.py`)
- [x] Script d'extraction pour `DODa-audio-dataset`, qui remplace la variante V3
- [ ] Amorçage d'un lexique français ↔ écriture arabe à partir de la colonne
      `mixte` de `daa-pairs`
- [ ] Liste de mots français fréquents par domaine (santé, technologie,
      administration, banque, école, commerce, etc.)
- [ ] Génération de phrases mixtes darija / français, avec cible en écriture
      arabe et cible mixte
- [ ] Ajout de bruit réaliste sur l'arabizi (apostrophes oubliées, voyelles
      supprimées, chiffres variables)
- [ ] Nouveau Testament en darija : traduction depuis le français (Groq) puis
      validation par un second modèle (Gemini)

## Modèle

- [x] Baseline déterministe (`baseline.py`) : CER 0,1735, exactitude 18,2 %
- [x] Harnais d'évaluation (`evaluate.py`), commande unique et reproductible
- [x] Score de confiance calibré (EF-03)
- [x] Comparaison aux modèles publics de translittération darija sur le même jeu de test
- [x] Choix de la configuration : ByT5-small, 15 000 pas
- [x] Entraînement de référence : mélange 3, CER 0,1033 et exactitude 32,2 % sur
      les 678 phrases d'évaluation
- [x] Évaluation : exactitude de phrase, CER et WER
- [x] Analyse d'erreurs par catégorie et au niveau du mot
- [x] Quantification en entier 8 bits et service REST
- [x] Validation humaine, registre d'erreurs et export pour le réentraînement
- [x] Cohérence des données : DODa-10K retirée, « ? » rétablis dans DODa-audio
- [x] Mise en service de `questions` : 129 couches en int8, calibration, 21
      contrôles de la chaîne complète
- [x] Application web : essayer une phrase, valider, historique, tableau de bord
- [ ] Robustesse aux fautes neuves : l'entraînement bruité ne généralise qu'à une
      faute sur quatre

## Documentation

- [x] Structure minimale de la documentation
- [x] Déploiement sur Read the Docs
- [x] Pages Modèle et Évaluation
- [x] Diagrammes d'architecture : {doc}`architecture`
- [x] État de l'art : {doc}`etat-de-lart`
- [x] Article avec intervalles de confiance et limites : {doc}`../article`
- [x] Documentation de l'API : {doc}`../service/api`

## Hors du projet

- **Campagne d'annotation** : le cadrage n'en demande pas. Les corrections
  viennent de la validation humaine des prédictions ({doc}`validation-humaine`).
