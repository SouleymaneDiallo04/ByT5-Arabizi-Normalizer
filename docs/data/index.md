# Vue d'ensemble des données

Le corpus rassemble des paires **darija en écriture arabe ↔ darija en lettres
latines (arabizi)**, issues de cinq jeux de données publics de Hugging Face,
remises dans un format unique. Les paires de NileChat, ajoutées à l'entraînement, sont décrites dans
{doc}`sources`.

| Source | Lignes |
|---|---|
| `DrIAmed/darija-youtube-dataset` | 2 706 |
| `MBZUAI-Paris/DODa-10K` | 10 000 |
| `OiQ/daa-pairs` | 112 814 |
| `Haitam03/doda_synthetic` | 64 260 |
| `atlasia/DODa-audio-dataset-V3` | 11 517 |
| **Total (avant nettoyage)** | **201 297** |
| **Après fusion et nettoyage** | **196 770** |
| Entraînement, sans les phrases du test | 186 861 |
| Développement, sans les phrases du test | 9 799 |

- {doc}`sources` : détail de chaque source et des colonnes utilisées
- {doc}`schema` : format des fichiers
- {doc}`reproduction` : comment reconstruire le corpus
- {doc}`limitations` : limites et précautions
