# ByT5-Arabizi-Normalizer

Ce projet convertit la darija marocaine écrite en arabizi, c'est-à-dire en lettres
latines et en chiffres, vers l'écriture arabe. Il s'appuie sur ByT5, un modèle qui
travaille directement sur les octets. Il change l'alphabet : il ne traduit pas.

```{graphique} /figures/fragments/octets.html

Deux sorties réelles du service. Chaque case montre un caractère, puis ses octets
en hexadécimal, les seules données que lit le modèle. Il doit déduire du contexte
si `3` est une lettre ou un nombre.
```

Sur 678 phrases écrites par des humains et absentes de l'entraînement, le modèle
aujourd'hui servi réduit de 39 % le taux d'erreur de caractères (CER) de la
baseline. Il rend 32,2 % des phrases exactement comme la référence, contre 17,6 %.
**Un candidat, pas encore en service, fait mieux :** il réduit le CER de la baseline
de 46 % et rend 34,1 % des phrases exactes. Ses écarts avec le modèle servi sont
établis pour les trois métriques sur ces phrases. L'ampleur du gain d'exactitude
reste incertaine, car changer la seule graine d'un entraînement peut déplacer
l'exactitude de 1,5 point. Les autres phrases ne sont pas toutes fausses : une
écriture correcte, mais différente de la référence, compte aussi comme une erreur. {doc}`L'article <article>` donne les intervalles de
confiance, les expériences qui n'ont pas fonctionné et les limites.

| Sur les 678 phrases d'évaluation | CER ↓ | WER ↓ | Exactitude ↑ |
|---|---:|---:|---:|
| Baseline, dictionnaire et règles | 0,1699 | 50,4 % | 17,6 % |
| ByT5, mélange 3, **servi** | 0,1033 | 38,9 % | 32,2 % |
| **ByT5, sans DODa-10K, candidat pas encore servi** | **0,0923** | **34,6 %** | **34,1 %** |

Les modèles sont mesurés en pleine précision. Le service utilise une version en
entier 8 bits du mélange 3 (CER de 0,1047 et exactitude de 31,3 %). Avant d'être
servi, le candidat doit être calibré, et sa version 8 bits vérifiée. Il faudra
aussi corriger un recul : il efface plus souvent un « ? » tapé que le modèle servi.
{doc}`L'article <article>` détaille ce défaut et sa cause probable.

## Par où commencer

::::{grid} 1 1 2 2
:gutter: 3

:::{grid-item-card} Lire l'article
:link: article
:link-type: doc

Méthode, résultats avec intervalles, études, erreurs et limites.
:::

:::{grid-item-card} Utiliser le service
:link: service/api
:link-type: doc

Lancer l'API, envoyer une phrase et lire la confiance.
:::

:::{grid-item-card} Comprendre le système
:link: project/architecture
:link-type: doc

Diagrammes C4, parcours d'une prédiction, base et boucle de correction.
:::

:::{grid-item-card} Reproduire le corpus
:link: getting-started/quickstart
:link-type: doc

Des sources publiques aux jeux d'entraînement et de test.
:::
::::

```{toctree}
:hidden:
:caption: Recherche

Article <article>
project/etat-de-lart
project/decisions
```

```{toctree}
:hidden:
:caption: Démarrage

getting-started/installation
getting-started/quickstart
```

```{toctree}
:hidden:
:caption: Système

project/overview
project/architecture
service/api
service/client
project/validation-humaine
```

```{toctree}
:hidden:
:caption: Données

data/index
data/sources
data/schema
data/reproduction
data/limitations
```

```{toctree}
:hidden:
:caption: Modèle

model/index
model/baseline
model/evaluation
model/lora
```

```{toctree}
:hidden:
:caption: Projet

project/roadmap
contributing
project/contributors
changelog
glossary
annotation/protocole
```
