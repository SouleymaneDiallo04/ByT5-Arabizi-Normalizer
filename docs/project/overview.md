# Présentation du projet

## Le problème

Sur les réseaux sociaux et les messageries, la darija marocaine est souvent écrite
en **arabizi**, avec des lettres latines et des chiffres : `3` peut noter ع, `7`
peut noter ح et `9` peut noter ق. Un même mot a plusieurs formes, comme `merci`,
`mersi` et `mrc`. La plupart des outils de traitement de l'arabe attendent pourtant
de l'écriture arabe.

## L'objectif

Convertir l'arabizi en darija écrite en caractères arabes, malgré les fautes, les
variantes et les abréviations. Le cadrage demande d'augmenter l'exactitude de
phrase et de réduire le taux d'erreur de caractères (CER) par rapport à une
baseline. Le système doit aussi être quantifié, rapide et conteneurisé. Chaque
prédiction doit être validée par une personne.

## Ce qui existe aujourd'hui

| Élément | État |
|---|---|
| Corpus | 186 861 paires d'entraînement issues de cinq jeux de données, et un jeu de développement séparé |
| Modèle servi | ByT5-small, mélange 3, quantifié en entier 8 bits |
| Évaluation | baseline et cinq modèles publics, mesurés sur les mêmes 678 phrases |
| Service | API REST documentée et conteneurisée, avec une confiance de 0 à 1 |
| Validation humaine | base dédiée, interface, registre d'erreurs et export pour le réentraînement |

{doc}`L'article <../article>` présente la méthode et les résultats, et
{doc}`l'architecture <architecture>` la construction du système.

## Ce qui est en cours

Le travail porte surtout sur la fiabilité du modèle : entrées bruitées, sources
aux écritures contradictoires et choix du prochain modèle à servir. La
{doc}`feuille de route <roadmap>` suit ces tâches.

## Hors du projet

Le système ne traduit pas la darija et n'identifie pas le dialecte. Il ne doit
pas non plus remplacer une forme régionale par une forme plus répandue, un défaut
encore observé.
