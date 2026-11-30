# Évaluation

Les métriques sont produites par **une seule commande**, comme l'exige le cahier
des charges. La baseline, le modèle ByT5 et les modèles publics auxquels nous
nous comparons passent tous par elle : si chacun calculait son propre CER, les
chiffres ne seraient pas comparables.

```bash
python -m evaluation.evaluate [fichier_de_predictions.csv]
```

Le fichier attendu contient au minimum les colonnes `prediction`, `darija` et
`darija_norm`. Les colonnes `mot_isole`, `annotator_dialect` et `topic`, quand
elles sont présentes, déclenchent les ventilations correspondantes.

## Les trois métriques

**Le CER** est le taux d'erreur de caractères : distance de Levenshtein entre la
prédiction et la référence, divisée par la longueur de la référence. Il est
calculé **au niveau du corpus**, somme des distances sur somme des longueurs.
Une moyenne des CER par phrase donnerait un poids excessif aux phrases courtes,
dont le jeu de test contient beaucoup.

**L'exactitude phrase** est la part des prédictions identiques à la référence,
caractère pour caractère.

**Le WER** est le taux d'erreur de mots : la même distance, comptée en mots, au
niveau du corpus. Le cadrage du projet impose les deux premières. Le WER s'y
ajoute parce que le mot est l'unité du vocabulaire que ce normaliseur doit
stabiliser. **Quand l'exactitude et le CER se contredisent, c'est lui qui
départage deux modèles.**

```{important}
Sur les 678 phrases d'évaluation, l'exactitude du mélange 3 a un intervalle à
95 % d'environ ± 3,5 points. Cet intervalle concerne un système **seul** et ne
suffit pas à comparer deux systèmes sur les mêmes phrases. Il faut pour cela
l'intervalle de leur **écart apparié**, qui peut être plus étroit. Les trois
métriques sont toujours données ensemble. {doc}`L'article <../article>` décrit
cette méthode et ses limites.
```

## Deux références, et ce que leur écart raconte

Le script mesure contre deux références :

- **le texte brut**, tel qu'il figure dans le jeu de test ;
- **la convention appliquée des deux côtés**, prédiction comprise : vocalisation
  retirée, point d'interrogation en arabe.

L'écart entre les deux chiffre ce que la convention orthographique coûte, et
protège de l'accusation d'avoir mesuré du bruit. Sur la baseline il est nul
(+0,0002), ce qui est normal : une table de règles ne produit jamais de
diacritiques. Il prendra son sens avec ByT5, qui apprendra la vocalisation de
ses données d'entraînement alors que le jeu de test n'en contient pas.

## Discipline d'usage du jeu de test

```{warning}
Un jeu de test n'est verrouillé que si l'on cesse de le regarder. Avec 850
items, quelques tours de « voyons ce que le modèle a raté et ajustons » suffisent
à l'éroder sans que rien ne le signale.
```

La mise au point se fait sur `dev.csv` et sur les 172 phrases de réglage. Les
678 autres phrases servent à la mesure, et chaque mesure est notée dans le
{doc}`journal des décisions <../project/decisions>`. **Elles ont toutefois aussi
servi à choisir entre les mélanges** : leurs scores peuvent donc être optimistes.
Il faudrait un nouveau jeu de test pour les confirmer.
