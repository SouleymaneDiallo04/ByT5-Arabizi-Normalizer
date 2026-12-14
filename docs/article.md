# Normaliser l'arabizi marocain au niveau des octets

{.auteurs}
**Souleymane Diallo** et **Hinimdou Morsia Guitdam**. Version de travail du
1er décembre 2026, non relue par des pairs.

::::{div} resume
**Résumé.** L'arabizi marocain écrit la darija avec des lettres latines et des
chiffres, sans orthographe fixe. Nous affinons ByT5-small, qui lit et produit des
octets, pour le convertir en écriture arabe. L'entraînement mêle 186 861 paires
issues de cinq jeux de données publics et 399 360 paires synthétiques. Sur 678
phrases de TerjamaBench, écrites par des humains et absentes de l'entraînement,
le modèle servi ramène le taux d'erreur de caractères (CER) d'une baseline à
dictionnaire et règles de 0,1699 à 0,0915, et porte l'exactitude de phrase de
17,6 à 33,6 %. Les deux écarts sont établis à 95 % sur ces phrases. Le premier
modèle servi atteignait 0,1033 et 32,2 % : les baisses du CER et du WER sont
établies, mais pas le gain d'exactitude, et changer la seule graine d'un
entraînement suffit à déplacer l'exactitude de 1,5 point. Les gains viennent de
corrections des données, chacune jugée par une règle fixée avant la mesure : une
source écrite phonétiquement est retirée, et les « ? » effacés d'une autre sont
rétablis. Le modèle est servi en entier 8 bits : quatre fois plus léger et deux
fois plus rapide, pour un CER de 0,0935. Chaque prédiction
enregistrée attend une validation humaine, et les corrections peuvent servir au
réentraînement. L'exactitude reste faible sur les phrases longues. Une part des
erreurs vient aussi de variantes d'écriture acceptables, que notre mesure à
référence unique ne reconnaît pas.

**Mots-clés :** darija, arabizi, translittération, ByT5, modèles au niveau des
octets, langues peu dotées, validation humaine.
::::

## Introduction

Sur les réseaux sociaux et les messageries, la darija s'écrit très souvent en
arabizi : `3` y note souvent ع, `7` note ح et `9` note ق. Cette écriture n'a pas
de norme. Un même mot a plusieurs formes, et un même signe plusieurs lectures,
comme le montre la {numref}`fig-octets`. La plupart des outils de traitement de
l'arabe attendent pourtant de l'écriture arabe.

La cible n'est pas fixe non plus : la darija en écriture arabe n'a pas
d'orthographe officielle. Les données appariées sont peu nombreuses et surtout
synthétiques. Enfin, les messages mêlent souvent la darija et le français.

```{graphique} /figures/fragments/octets.html
:name: fig-octets

**Un même chiffre, deux lectures.** Deux sorties réelles du premier modèle servi,
le mélange 3 en int8. Chaque case montre un caractère, puis ses octets UTF-8 en hexadécimal : un
octet par caractère latin de ces phrases, deux par lettre arabe. Le modèle ne voit
que les octets et doit déduire du contexte la lecture du chiffre, en jaune. La
sortie se lit de droite à gauche. Les deux bandes ne sont pas alignées entre elles.
```

Nous présentons :

1. **un modèle** de translittération de l'arabizi marocain, comparé à une
   baseline et à cinq modèles publics sur les mêmes phrases ;
2. **une étude de la composition des données**, qui porte sur la part de données
   synthétiques et sur l'exposition au corpus du projet, résultats nuls compris ;
3. **une quantification** en entier 8 bits, choisie par une règle fixée avant
   la mesure ;
4. **un service complet** : API REST, confiance calibrée, validation humaine
   obligatoire et registre d'erreurs pour le réentraînement.

## Travaux voisins

La conversion de l'arabizi a d'abord été étudiée pour l'égyptien et d'autres
variétés, par correspondances apprises et modèle de langue {footcite:p}`darwish2014`,
ou par translittération automatique {footcite:p}`albadrashiny2014`. Elle s'est aussi
appuyée sur des corpus annotés {footcite:p}`bies2014`, puis sur des modèles
séquence-à-séquence {footcite:p}`shazal2020`. Pour la darija marocaine, deux travaux
récents annoncent 92 et 93 % de mots justes {footcite:p}`hajbi2025,aitelouli2026`.
Le premier s'appuie sur des paires de mots, le second est évalué sur des mots, et
nous n'avons pu consulter que leurs résumés. Ces résultats ne se comparent pas à
une évaluation sur des phrases : sur nos données, le même modèle est exact sur
73,1 % des mots isolés, mais sur 22,4 % des autres entrées.

ByT5 travaille sur les octets, sans vocabulaire de sous-mots. Sur le jeu de
translittération Dakshina, sa version *small* obtient un CER de 9,8 %, contre
20,7 % pour mT5, et il résiste mieux au bruit {footcite:p}`xue2022`. Les conventions
CODA {footcite:p}`habash2012` et CODA\* {footcite:p}`habash2018` proposent une
orthographe pour les dialectes, mais nous n'avons pas trouvé de corpus marocain
apparié qui les suive. {doc}`L'état de l'art <project/etat-de-lart>` détaille ces
travaux et leurs limites.

## Tâche et notations

Soit $\mathcal{B} = \{0, \dots, 255\}$ l'ensemble des octets. L'entrée est une
phrase en arabizi $x \in \mathcal{B}^{*}$ et la cible $y \in \mathcal{B}^{*}$ est
la même phrase en écriture arabe, toutes deux codées en UTF-8. Le modèle,
de paramètres $\theta$, produit la sortie jeton par jeton :

```{math}
:label: eq-modele

p_\theta(y \mid x) = \prod_{t=1}^{T} p_\theta\left(y_t \mid y_{<t},\, x\right),
```

où $T$ est la longueur de la cible et $y_T$ le jeton de fin de séquence. Le
modèle peut aussi produire des jetons spéciaux, comme celui-ci, en plus des
octets. L'entraînement minimise l'entropie croisée moyenne par jeton. Le décodage
est **glouton** : il choisit à chaque étape le jeton le plus probable,
$\hat{y}_t = \arg\max_{b}\, p_\theta(b \mid \hat{y}_{<t}, x)$, jusqu'au jeton de
fin ou à la longueur maximale.

La tâche change l'alphabet. Elle ne traduit pas, ne corrige pas la langue et ne
doit pas remplacer une forme régionale par une forme plus répandue.

## Données

### Corpus du projet

Le corpus réunit cinq jeux de données publics ({doc}`sources <data/sources>`).
Plus de 90 % de ses lignes sont produites ou corrigées par des modèles. Après la
fusion et le retrait des doublons, il compte 196 770 paires. Nous avons retiré
les 110 qui recoupaient le jeu de test. Les autres forment un jeu
d'entraînement de 186 861 paires et un jeu de développement de 9 799. Une même
phrase ne se retrouve jamais dans les deux, et le jeu de développement ne contient
aucune paire marquée comme ambiguë.

### Données synthétiques

NileChat {footcite:p}`elmekki2025` publie des textes marocains générés, avec leur
conversion en arabizi faite par un modèle de langue. En rapprochant ces textes par
leurs identifiants, nous obtenons 3 282 816 paires. Nous avons retiré 628
recoupements avec le jeu de test et 134 029 doublons. Il reste 3 148 159 paires,
dont une partie seulement est tirée pour chaque entraînement.

### Jeu de test

TerjamaBench {footcite:p}`terjamabench` compte 850 entrées de huit variétés
régionales et d'une catégorie sans région, préparées à la main pour évaluer la
traduction. Nous utilisons ses colonnes arabizi et darija, avec **une seule
référence par phrase**. Un tirage stratifié par thème et par variété les sépare
en deux jeux ({numref}`tab-jeux`).

```{table} Rôle de chaque jeu.
:name: tab-jeux

| Jeu | Taille | Rôle |
|---|---:|---|
| Entraînement | 186 861 paires | apprentissage, avec les paires de NileChat |
| Développement | 9 799 paires | choix du point de sauvegarde et calibration |
| Réglage (TerjamaBench) | 172 phrases | choix des couches à quantifier et du mode d'appel des modèles publics |
| Évaluation (TerjamaBench) | 678 phrases | mesure des systèmes ; a aussi servi à choisir le modèle servi ([limites](#article-limites)) |
```

Le réglage vient de TerjamaBench, car le jeu de développement est trop proche de
l'entraînement. Le premier modèle affiné y obtient un CER de 0,0473, contre 0,1146
sur le test.

## Méthode

### Modèle et entraînement

Nous affinons `google/byt5-small`, qui compte environ 300 millions de paramètres,
sur deux GPU T4. Les réglages du **mélange 3**, premier modèle servi et point de
départ des modèles suivants, sont donnés dans le {numref}`tab-reglages`. Le modèle
servi aujourd'hui, `questions`, reprend ses poids pour 7 500 pas, avec les données
corrigées ([section suivante](#article-en-cours)).

```{table} Réglages d'entraînement du mélange 3.
:name: tab-reglages

| Réglage | Valeur |
|---|---|
| Budget | 15 000 pas de 64 exemples, soit 960 000 exemples |
| Composition | corpus du projet : 560 640 exemples (58,4 %), soit environ trois passages ; NileChat : 399 360 (41,6 %), en un passage |
| Optimisation | taux initial de 3 × 10⁻⁴, décroissance linéaire, précision mixte fp16, graine 42 |
| Longueurs maximales | 192 jetons en entrée et 288 en sortie, fin de séquence comprise |
| Lots | phrases de longueur proche regroupées |
| Sélection | contrôle tous les 5 000 pas, modèle de plus faible perte sur le jeu de développement |
```

La perte de développement baisse à chaque contrôle : 0,1372, 0,1203, puis 0,1155.
Le dernier point de sauvegarde est donc retenu. Le modèle n'a pas convergé ;
l'effet d'un entraînement plus long est mesuré [plus loin](#article-etudes).

### Baseline

La baseline déterministe remplace d'abord chaque mot à l'aide d'une table apprise
sur le corpus d'entraînement. Un couple de mots y entre s'il est vu au moins trois
fois et s'il couvre au moins la moitié des correspondances de ce mot. Les mots
absents de la table sont convertis par des règles, caractère par caractère
({doc}`détails <model/baseline>`).

## Protocole d'évaluation

### Métriques

Soient $N$ phrases, $r_i$ la référence et $\hat{y}_i$ la sortie de la phrase $i$,
toutes deux normalisées de la même façon : forme NFKC, sans vocalisation, espaces
réduits, `?` et `;` remplacés par leurs équivalents arabes. La distance de
Levenshtein est notée $d_c$ entre caractères Unicode et $d_m$ entre mots ; $|r|_c$
et $|r|_m$ sont les longueurs en caractères et en mots. Nous mesurons :

```{math}
:label: eq-metriques

\begin{gathered}
\mathrm{CER} = \frac{\sum_{i=1}^{N} d_c(\hat{y}_i, r_i)}{\sum_{i=1}^{N} |r_i|_c},
\qquad
\mathrm{WER} = \frac{\sum_{i=1}^{N} d_m(\hat{y}_i, r_i)}{\sum_{i=1}^{N} |r_i|_m}, \\[1.2ex]
\mathrm{SA} = \frac{1}{N} \sum_{i=1}^{N} \mathbb{1}\left[\hat{y}_i = r_i\right].
\end{gathered}
```

Le cadrage du projet impose l'exactitude de phrase (SA) et le CER. Le WER les
complète. Les taux CER et WER divisent la somme des distances par la somme des
longueurs : une phrase courte n'y pèse pas autant qu'une phrase longue.

### Incertitude

Les intervalles à 95 % viennent d'un bootstrap : $B = 10\,000$ tirages de $N$
phrases avec remise, puis les quantiles à 2,5 et 97,5 %. Pour un écart entre deux
systèmes, **les mêmes phrases sont tirées pour les deux** :

```{math}
:label: eq-bootstrap

\Delta^{(b)} = M\left(S_2, I^{(b)}\right) - M\left(S_1, I^{(b)}\right),
\qquad b = 1, \dots, B,
```

où $I^{(b)}$ est la liste des phrases du tirage $b$ et $M(S, I)$ la métrique du
système $S$ sur la liste $I$. Un écart est dit **établi** si son intervalle ne
contient pas zéro. Certaines comparaisons indiquent aussi un test du signe
bilatéral exact sur les phrases modifiées.

Cette mesure suppose les phrases indépendantes. Elle compare les sorties de deux
modèles déjà entraînés et ne couvre pas la variation d'un entraînement à l'autre.
**Un écart établi montre donc que ces deux modèles diffèrent, pas que le changement
testé en est la cause.** Seules deux configurations ont été entraînées avec deux
graines ([section dédiée](#article-en-cours)). La mesure ne corrige ni les
comparaisons multiples, ni le réemploi des phrases d'évaluation.

## Résultats

### Comparaison principale

```{table} Résultats sur les 678 phrases d'évaluation, en pleine précision pour les modèles, avec des intervalles à 95 %.
:name: tab-resultats

| Système | CER ↓ | WER ↓ | SA ↑ |
|---|---:|---:|---:|
| Baseline, dictionnaire et règles | 0,1699 [0,1619 ; 0,1783] | 50,4 % [48,3 % ; 52,6 %] | 17,6 % [14,7 % ; 20,4 %] |
| ByT5, corpus seul | 0,1087 [0,1012 ; 0,1163] | 40,3 % [38,1 % ; 42,6 %] | 29,4 % [25,8 % ; 32,9 %] |
| ByT5, mélange 1 | 0,1016 [0,0943 ; 0,1094] | 38,1 % [35,9 % ; 40,4 %] | 29,6 % [26,3 % ; 33,2 %] |
| ByT5, mélange 2 | 0,1089 [0,1011 ; 0,1174] | 40,0 % [37,7 % ; 42,4 %] | 31,4 % [27,9 % ; 35,0 %] |
| ByT5, mélange 3 | 0,1033 [0,0958 ; 0,1113] | 38,9 % [36,6 % ; 41,3 %] | 32,2 % [28,6 % ; 35,7 %] |
| ByT5, sans DODa-10K | 0,0923 [0,0845 ; 0,1007] | 34,6 % [32,4 % ; 36,9 %] | 34,1 % [30,4 % ; 37,8 %] |
| **ByT5, questions (servi)** | 0,0915 [0,0837 ; 0,1001] | 34,3 % [32,1 % ; 36,7 %] | 33,6 % [29,9 % ; 37,3 %] |
```

```{graphique} /figures/fragments/systemes.html
:name: fig-systemes

**CER et exactitude de chaque système.** Les traits sont les intervalles à 95 %.
Les phrases sont les mêmes pour tous : deux intervalles qui se recouvrent ne
suffisent donc pas à conclure, et les écarts appariés sont dans le
{numref}`tab-ecarts`. Les valeurs, WER compris, s'affichent sous la figure.
```

```{table} Écarts appariés entre systèmes, sans règles de sortie, avec leur intervalle à 95 %. WER et SA sont en points de pourcentage.
:name: tab-ecarts

| Écart | CER | WER | SA |
|---|---:|---:|---:|
| Mélange 3 − baseline | −0,0666 [−0,0757 ; −0,0577] | −11,5 [−13,9 ; −9,1] | +14,6 [+11,2 ; +18,1] |
| Mélange 3 − corpus seul | −0,0054 [−0,0114 ; +0,0007] | −1,4 [−3,0 ; +0,1] | +2,8 [+0,7 ; +4,9] |
| Sans DODa-10K − mélange 3 | −0,0110 [−0,0171 ; −0,0050] | −4,3 [−5,9 ; −2,8] | +1,9 [+0,1 ; +3,7] |
| Questions − mélange 3 | −0,0118 [−0,0179 ; −0,0057] | −4,6 [−6,1 ; −3,0] | +1,5 [−0,4 ; +3,4] |
| Questions − baseline | −0,0784 [−0,0873 ; −0,0696] | −16,1 [−18,4 ; −13,7] | +16,1 [+12,5 ; +19,6] |
```

**Face à la baseline, les trois écarts sont établis.** Le mélange 3 réduit le CER
de 39 %, et le modèle servi, `questions`, réduit le CER de la baseline de 46 %.

**Face au mélange 3, `questions` réduit le CER et le WER, et ces deux écarts sont
établis. Son gain de SA ne l'est pas.** Il a été entraîné plus longtemps, avec une
source de plus, une source de moins et des « ? » rétablis : cette comparaison
n'attribue le gain à aucun de ces changements. Le modèle sans DODa-10K, qui précède
`questions`, efface près d'un « ? » tapé sur dix. Chaque étape est décrite dans la
[section suivante](#article-en-cours).

**Face au même modèle affiné sur le corpus seul, seul le gain de SA est établi.**
Les baisses du CER et du WER sont compatibles avec un écart nul. De plus, les deux
entraînements voient le corpus environ trois fois, mais le mélange 3 fait 15 000
pas au lieu de 8 760. Cette comparaison ne sépare donc pas l'effet des données
synthétiques de celui d'un entraînement plus long.

### Comparaison aux modèles publics

Cinq modèles publics ont été mesurés sur ces mêmes phrases
({numref}`tab-publics`). Le mode d'appel de chacun a été choisi sur le réglage.

```{table} Modèles publics sur les 678 phrases d'évaluation.
:name: tab-publics

| Système | Visait | CER ↓ | WER ↓ | SA ↑ |
|---|---|---:|---:|---:|
| **ByT5, mélange 3** | darija marocain | **0,1033** | **38,9 %** | **32,2 %** |
| akachkach, ByT5 | darija | 0,2477 | 48,1 % | 24,3 % |
| masterofaudio, ByT5, mot par mot | arabe du Golfe | 0,2499 | 73,2 % | 9,3 % |
| AtlasIA, Transformer, mot par mot | darija marocain | 0,2929 | 69,0 % | 9,9 % |
| Haitam03, mT5 | darija marocain | 0,3121 | 65,4 % | 10,0 % |
| Khenafif, mBART | darija algérien | 0,6055 | 93,0 % | 0,4 % |
```

Ce tableau ne juge pas ces modèles sur la tâche pour laquelle ils ont été conçus.
Certains visent un autre dialecte ou des mots isolés, et leur jeu d'entraînement
n'est pas toujours documenté. Le CER et la SA ne les classent pas toujours dans
le même ordre : le modèle d'akachkach a un CER plus élevé que notre baseline,
mais une meilleure SA.

### Effet de la longueur

```{graphique} /figures/fragments/longueurs.html
:name: fig-longueurs

**Exactitude selon la longueur de la référence.** Les traits sont les intervalles
à 95 %. Lorsque toutes les phrases d'un groupe sont fausses, le bootstrap ne
fournit pas d'intervalle utile : celui de la baseline, à neuf mots et plus, ne
prouve donc pas un taux exactement nul.
```

Une seule erreur suffit à rendre une phrase fausse. La SA chute donc avec la
longueur ({numref}`fig-longueurs`) : de 72,6 % pour les références d'un mot à
3,4 % à partir de neuf mots. Le modèle devance la baseline dans chaque groupe,
mais le dernier ne compte que 59 phrases.

### Variétés régionales

```{graphique} /figures/fragments/regions.html
:name: fig-regions

**CER selon la variété régionale.** Le nombre à côté de chaque nom est celui des
phrases, et les traits sont les intervalles à 95 %. « Sans région » regroupe les
phrases que TerjamaBench ne rattache à aucune ville.
```

Le modèle a un CER observé plus bas que la baseline pour les neuf catégories
({numref}`fig-regions`), mais l'écart varie. Guelmim et Nador gardent les CER les
plus élevés (0,1806 et 0,1507). Avec 20 et 17 phrases, leurs intervalles sont
larges, et ces résultats sont indicatifs. La variété est celle indiquée pour
l'annotateur : elle ne décrit pas forcément chaque mot de la phrase.

(article-etudes)=
## Études et résultats négatifs

### Composition des données

Les mélanges font varier deux éléments : la part de NileChat et l'exposition au
corpus du projet ({numref}`tab-melanges`).

```{table} Composition des mélanges et résultats observés sur l'évaluation. « Passages » donne le nombre de fois où le corpus du projet est vu. La dernière colonne compte les sorties qui contiennent du latin.
:name: tab-melanges

| Modèle | NileChat | Passages | CER ↓ | WER ↓ | SA ↑ | Avec du latin ↓ |
|---|---:|---:|---:|---:|---:|---:|
| Corpus seul | 0 % | 3 | 0,1087 | 40,3 % | 29,4 % | 4 |
| Mélange 1 | 50 % | 1,5 | 0,1016 | 38,1 % | 29,6 % | 7 |
| Mélange 2 | 33 % | 3 | 0,1089 | 40,0 % | 31,4 % | 2 |
| Mélange 3 | 42 % | 3 | 0,1033 | 38,9 % | 32,2 % | 1 |
```

Entre les mélanges 2 et 3, l'exposition au corpus et le tirage par longueur sont
les mêmes. La part de NileChat change, et avec elle le nombre total de pas : 13 140
puis 15 000. Sur l'évaluation, les opérations d'édition classées en
voyelles longues passent alors de 760 à 722, et celles classées en espaces et
agglutination de 274 à 254.

Entre les mélanges 1 et 2, le mélange 1 a moins d'erreurs de voyelles, mais laisse
davantage de français en latin. Cela s'accorde avec deux hypothèses : NileChat
rendrait l'écriture des voyelles plus régulière, et le corpus apprendrait à
translittérer le français. Ces deux modèles diffèrent toutefois aussi par leur
tirage et leur nombre de pas. **Cette étude ne démontre donc pas d'effet
causal**, et aucun de ces mélanges n'a été entraîné avec une autre graine.

### Ce qui n'a pas fonctionné

**Augmenter les graphies.** Nous avons porté le corpus à 498 290 lignes en
permutant des graphies arabizi attestées, à nombre de pas égal. Le CER est resté
le même : 0,1085 contre 0,1087. Cet écart change de signe selon qu'il est mesuré
sur 678 ou 850 phrases.

**Changer de décodage.** Aucune méthode essayée n'améliore le CER du décodage
glouton ({numref}`tab-decodage`). La bonne phrase est pourtant présente dans le
faisceau pour 54,3 % des entrées. Ce plafond suppose un choix parfait, qui
connaîtrait la référence. La première hypothèse du faisceau améliore la SA
de 1,1 point, mais dégrade le CER.

```{table} Décodages essayés avec le modèle affiné sur le corpus seul, sur l'évaluation. Le WER n'a pas été relevé pour ces essais.
:name: tab-decodage

| Choix de la sortie | CER ↓ | SA ↑ |
|---|---:|---:|
| **Décodage glouton (retenu)** | **0,1087** | 29,4 % |
| Première hypothèse du faisceau | 0,1158 | 30,5 % |
| Consensus | 0,1143 | 25,5 % |
| Score combiné, réglé sur le développement | 0,1138 | 28,8 % |
| Score combiné, réglé sur les phrases de réglage | 0,1163 | 26,7 % |
| *Choix parfait, inaccessible en pratique* | *0,0622* | *54,3 %* |
```

**Entraîner plus longtemps.** Nous avons prolongé le mélange 3 de 7 500 pas, avec
un taux initial de 10⁻⁴. Le CER change de −0,0029 [−0,0074 ; +0,0010], le WER de
−0,5 point [−1,6 ; +0,5] et la SA de −0,6 point [−1,9 ; +0,7] : aucun écart n'est
établi. Ce modèle sert de témoin aux expériences de même durée.

## Analyse des erreurs

**Par mot, avec le modèle affiné sur le corpus seul, sur les 850 phrases.** Il
écrit 64,6 % des mots exactement comme la référence. Le coût des autres se répartit
entre les mots différents (47,9 %), les découpages différents (38,0 %) et les
variantes de voyelle longue (14,1 %). Une « variante » s'écarte de la référence,
sans être forcément une erreur de langue.

**Mots jamais vus, avec le mélange 3, sur les 850 phrases.** Parmi les 1 179 mots
de référence manqués, 199 (16,9 %) sont absents à la fois du corpus du projet et de
l'ensemble du fichier NileChat. Comme ce mélange n'a vu qu'une partie de NileChat,
la part des mots absents de son entraînement peut être plus élevée, jusqu'à 26,2 %,
la part absente du corpus seul. La plupart des mots manqués ont donc été vus à
l'entraînement, sans être écrits ici comme la référence.

**Formes régionales.** La lecture des erreurs du premier modèle affiné a montré
des remplacements par des formes plus répandues. Par exemple, `bit` peut devenir
بغيت au lieu de بيت.

**Hamzas.** En neutralisant les hamzas portées par l'alif (أ, إ et آ deviennent
ا) dans la sortie et la référence, le CER passe de 0,1033 à 0,0989, le WER de 38,9 à
37,5 %, et la SA de 32,2 à 33,9 %. Cette mesure secondaire aide à comprendre les
erreurs. La mesure stricte reste la principale.

## Quantification et service

La quantification dynamique en entier 8 bits (int8) porte sur les couches
linéaires. En l'appliquant à toutes ces couches, un essai antérieur avait
multiplié le CER par 3,8. Nous avons donc mesuré chaque groupe séparément, sur les
172 phrases de réglage ({numref}`tab-groupes`).

```{table} Effet de la quantification d'un seul groupe de couches, sur le réglage.
:name: tab-groupes

| Groupe quantifié | Couches | CER rapporté à la pleine précision |
|---|---:|---:|
| Attention de l'encodeur | 48 | 1,00 |
| Entrée des feed-forward de l'encodeur | 24 | 1,00 |
| **Sortie des feed-forward de l'encodeur** | 12 | **1,19** |
| Attention du décodeur | 32 | 1,01 |
| Entrée des feed-forward du décodeur | 8 | 1,02 |
| Sortie des feed-forward du décodeur | 4 | 0,95 |
| **Tête de sortie** | 1 | **2,03** |
```

Ces rapports ont été mesurés sur le mélange 3, en décodant les phrases par lots.
Ils ont d'abord fait garder les deux groupes en gras en pleine précision, soit 116
couches quantifiées sur 129. Or, en int8, la composition d'un lot change certaines
sorties : 11 des 64 phrases testées, contre aucune en pleine précision. Le service
décode donc chaque phrase seule. Sur 172 phrases, quelques sorties tronquées
suffisent aussi à dominer ces rapports.

Pour le modèle servi, `questions`, une règle fixée avant la mesure a donc comparé
chaque configuration au même modèle en pleine précision, phrase par phrase, sur le
réglage : 116 couches, ou les 129. Aucune ne dégrade significativement les
phrases. La règle retient alors les 129 couches, qui quantifient le plus. Cette
configuration a été mesurée une seule fois sur l'évaluation
({numref}`tab-service`).

```{table} Le modèle servi, questions, sur les 678 phrases d'évaluation, décodé une phrase à la fois sur processeur. Latences mesurées sur la même machine, avec 2 fils de calcul.
:name: tab-service

| | Pleine précision | int8, 129 couches |
|---|---:|---:|
| CER ↓ | 0,0915 | 0,0935 |
| WER ↓ | 34,3 % | 34,9 % |
| SA ↑ | 33,6 % | 34,2 % |
| Taille | 1 199 Mo | 302 Mo |
| Latence médiane ↓ | 0,99 s | 0,52 s |
| Latence, 90ᵉ percentile ↓ | 1,76 s | 1,01 s |
```

Face à la pleine précision, 83 phrases sont meilleures en int8 et 84 pires
(p = 1). Sans compter les « ? », le CER augmente toutefois de 0,0031
[+0,0004 ; +0,0057] : l'écart est petit, mais établi. À travers l'API, sur un PC
portable, la latence médiane est de 1,07 s par phrase. Le service refuse les
entrées de plus de 191 octets au lieu de les tronquer.
{doc}`L'architecture <project/architecture>` et {doc}`l'API <service/api>` sont
documentées à part.

## Confiance et validation humaine

Soient $\hat{y}_1, \dots, \hat{y}_T$ les jetons produits, fin de séquence
comprise. La confiance brute est la moyenne géométrique de leurs probabilités :

```{math}
:label: eq-confiance

c(\hat{y}, x) = \exp\left(\frac{1}{T} \sum_{t=1}^{T}
\log p_\theta\left(\hat{y}_t \mid \hat{y}_{<t},\, x\right)\right) \in [0, 1].
```

Les valeurs brutes se concentrent près de 1 et se lisent donc mal. Le service
renvoie leur **rang** parmi les confiances $c_1, \dots, c_n$ de $n = 2\,000$
phrases du jeu de développement, arrondi au centième :

```{math}
:label: eq-rang

\rho(c) = \frac{1}{n} \left(\sum_{j=1}^{n} \mathbb{1}\left[c_j < c\right]
+ \frac{1}{2} \sum_{j=1}^{n} \mathbb{1}\left[c_j = c\right]\right).
```

Ce rang n'est **pas** une probabilité que la sortie soit juste. Un rang de 0,10
signifie qu'environ 90 % des phrases de développement avaient une confiance plus
élevée. Sur l'évaluation, en int8, l'aire sous la courbe ROC (AUROC) vaut 0,691 :
c'est la probabilité qu'une phrase fausse reçoive une confiance plus basse qu'une
phrase juste. Elle vaut 0,776 sans les mots isolés.

Dans une relecture simulée sans les mots isolés, omettre les 10 % de phrases les
plus sûres fait manquer 3,5 % des phrases fausses. **La confiance donne seulement
l'ordre de relecture.** Le projet demande de valider chaque prédiction. Avec
`docker compose`, le service l'enregistre dans une base dédiée avant de répondre,
et refuse de répondre si la base est injoignable. Une personne confirme, corrige
ou écarte ensuite la sortie. Les corrections forment le registre d'erreurs. Leur
export pour le réentraînement retire les phrases du jeu de test
({doc}`fonctionnement <project/validation-humaine>`).

(article-en-cours)=
## Du mélange 3 au modèle servi

Chaque étape ci-dessous repart des poids du mélange 3, pour 7 500 pas, et a été
jugée par une règle écrite avant de lire ses résultats ({doc}`journal des décisions
<project/decisions>`).

**Première étape, ajouter une source.** Partir des poids du mélange 3 et ajouter
des paires de `moul_sout`, sans les lignes dont la cible contient du latin, donne
le modèle `cbc759e`. En pleine précision, son CER est de 0,0946, son WER de 36,0 % et sa
SA de 32,4 % sur l'évaluation. Le témoin a reçu le même nombre de pas, sans
`moul_sout`. Par rapport à lui ({numref}`tab-candidat`), les gains de CER et
de WER sont établis, mais pas celui de SA. Cette source est synthétique et n'a
pas de licence affichée.

```{table} Écarts appariés entre le modèle cbc759e et son témoin, avec leur intervalle à 95 %. WER et SA sont en points de pourcentage.
:name: tab-candidat

| | CER | WER | SA |
|---|---:|---:|---:|
| `cbc759e` − témoin | −0,0058 [−0,0102 ; −0,0017] | −2,3 [−3,9 ; −0,9] | +0,9 [−0,7 ; +2,7] |
```

**Cibles harmonisées.** Le même entraînement que `cbc759e`, avec deux
conventions d'écriture unifiées dans les cibles, gagne en SA. Avec ces conventions
appliquées aux sorties des deux modèles, l'écart est de +1,5 point [+0,3 ; +2,8].
Il est de −0,0004 [−0,0027 ; +0,0018] pour le CER et de −0,8 point [−1,6 ; +0,1]
pour le WER. **Il n'a pourtant pas été retenu :** la règle fixée avant la mesure
demandait aussi nettement plus de phrases améliorées que dégradées. Il y en a 61
contre 47 (p = 0,21). Les 172 phrases de réglage ne confirment pas ce gain. Sans
compter les `؟`, il n'est plus établi : +1,0 point [−0,1 ; +2,4].

**Vérification avec une autre graine.** Les deux entraînements ont été refaits avec
la graine 143 au lieu de 43. La règle et le programme qui l'applique ont été
publiés avant de lire les prédictions. La comparaison qui décide, au pas 7 500, ne
retrouve pas le gain de SA : −0,6 point [−1,9 ; +0,7]. Celle de contrôle porte sur
les modèles gardés selon leur perte de validation, au pas 5 000. Elle donne
+1,3 point [+0,0 ; +2,8], mais le modèle harmonisé y perd significativement plus de
`؟` (11 retirés, 1 ajouté, p = 0,006). **Le résultat est non concluant, et
l'harmonisation des cibles n'est pas retenue.** Cela ne prouve pas qu'elle n'a
aucun effet.

**Changer la seule graine déplace la SA.** Entre les deux témoins, qui ont les mêmes
données et 7 500 pas, la SA passe de 32,7 à 34,2 % : +1,5 point [+0,1 ; +2,9]. Entre
les deux modèles harmonisés, l'écart est de −0,6 point [−2,1 ; +0,9]. Pour les
témoins, le CER varie de +0,0008 [−0,0016 ; +0,0033] et le WER de −0,2 point
[−1,1 ; +0,7] ; pour les modèles harmonisés, de +0,0021 [−0,0007 ; +0,0049] et
+0,7 point [−0,1 ; +1,6]. Les mêmes règles de sortie sont appliquées à tous les
modèles. Sans compter les `؟`, les écarts de SA sont de +0,4 point [−0,7 ; +1,8] pour
les témoins et de −0,7 point [−2,1 ; +0,6] pour les modèles harmonisés : **la
présence des `؟` explique une grande partie de l'écart entre les témoins**. Deux
paires ne suffisent pas pour bien estimer cette variation, mais **un
écart de SA de 1 à 2 points entre deux entraînements uniques ne suffit pas à
attribuer un gain au changement testé**.

**Robustesse.** Entraîner `cbc759e` avec trois types de fautes améliore ses
résultats sur ces fautes. Aucun gain significatif n'apparaît sur les trois autres
fautes testées (p = 0,20, 0,33 et 0,83). Des travaux en traduction automatique ont
déjà observé que ce type de gain se généralise mal {footcite:p}`belinkov2018`.

**Cohérence des cibles.** Dans DODa-10K, trois formes phonétiques repères
représentent 95 à 98 % des cas où leur mot apparaît. Parmi ses lignes
d'entraînement, 86,9 % ont le même arabizi qu'une ligne d'une autre source, mais
une cible différente. Les auteurs d'Atlas-Chat décrivent l'écriture arabe de DODa
comme convertie automatiquement {footcite:p}`shang2025`, ce qui est une explication
possible.

**Deuxième étape, retirer DODa-10K : le candidat.** Le même entraînement que
`cbc759e`, sans cette source, remplit les quatre conditions fixées avant la mesure.
Les règles de sortie sont appliquées aux deux modèles. À ce moment, chacun n'avait
été entraîné qu'une fois. Un détecteur automatique signale les sorties écrites en phonétique.
Quand l'entrée commence par une majuscule, il en signale 8 sur 394, contre 42 pour
`cbc759e`. Le WER baisse de 1,3 point [−2,4 ; −0,3]. Le CER ne change pas
significativement. Les 172 phrases de réglage ne confirment pas les gains, sans les
contredire non plus.

**Les points d'interrogation faussent une partie du gain de SA.** Face à
`cbc759e`, la SA gagne 1,9 point [+0,3 ; +3,5]. Mais parmi les questions probables
d'après leur traduction anglaise, le candidat retire 10 `؟` et en ajoute 1
(p = 0,012). Sur les 10 retirés, 9 manquaient dans la référence : le score peut donc
monter alors que la sortie est moins bonne. Sans compter les `؟`, ce gain de SA
n'est plus établi : +1,0 point [−0,4 ; +2,5]. Celui de WER le reste : −1,1 point
[−2,2 ; −0,2]. Ce contrôle, ajouté après avoir vu ces résultats, ne change pas le
verdict.

**Ce qui se retrouve face au second témoin.** Le candidat a ensuite été comparé au
témoin entraîné avec la graine 143. Cette comparaison, exploratoire, ne change pas
le verdict. Sur les phrases propres, les sorties en écriture phonétique passent de
20 à 7 face au premier témoin et de 21 à 7 face au second, sur 440 (p < 0,001 pour
les deux). Entre les deux témoins, l'écart est négligeable (p = 1). Le WER sans les
`؟` baisse aussi face aux deux : −1,1 point [−2,2 ; −0,2], puis −1,3 point
[−2,4 ; −0,1]. En revanche, **deux écarts ne sont pas confirmés** :

- le gain de SA n'est plus que de +0,4 point [−1,2 ; +2,1] ;
- la baisse des `؟` sur les questions probables disparaît : le second témoin et le
  candidat en écrivent chacun 44 sur 113, contre 53 pour le premier témoin.

Ces deux écarts ne peuvent donc pas être attribués au retrait de DODa-10K. Le
candidat n'a été entraîné qu'une fois.

Face au mélange 3, les trois gains restent établis même sans les
`؟`, règles de sortie appliquées aux deux modèles : CER −0,0100 [−0,0159 ; −0,0041],
WER −4,1 points [−5,6 ; −2,6] et SA +2,1 points [+0,4 ; +3,8]. Le candidat retire
5 `؟` au mélange 3 et en ajoute 1 (p = 0,22). Cette comparaison n'était pas prévue
par la règle. Les gains de CER et de WER face au mélange 3 sont aussi établis pour
les deux témoins et pour le modèle harmonisé de la seconde graine. Le gain de SA
est positif pour ces trois modèles, mais il n'est établi que pour le second témoin.

**Le candidat efface plus souvent un « ? » tapé.** Le tableau de robustesse ignorait
cette perte : pour le bruit « ponctuation répétée », il compare les sorties sans
ponctuation. Parmi les phrases d'évaluation avec ce bruit, 286 contiennent un
« ? », sous des formes comme `???` ou `?!`. Le candidat en perd le `؟` dans 25 cas,
contre 8 pour `cbc759e` (19 `؟` retirés, 2 rétablis, p < 0,001). Il fait aussi
moins bien que la version servie du mélange 3, en entier 8 bits, qui le perd dans
7 cas (20 retirés, 2 rétablis, p < 0,001). La quantification peut contribuer à ce
second écart. Sur les phrases propres, le candidat et `cbc759e` en rendent chacun
30 sur 32. La cause probable est dans les données. Sur les 1 721 lignes des deux
versions de DODa-audio dont l'arabizi contient un « ? », seules 205 ont un `؟` en
arabe. Dans DODa-10K, retirée pour entraîner le candidat, 99,1 % le gardent. Cette
explication n'est pas démontrée. Face au second témoin aussi, le candidat retire
18 `؟` et en rétablit 2 : cette perte ne vient donc pas de la graine.

**Troisième étape, rétablir les « ? » : `questions`, le modèle servi.** Une règle
ajoute le `؟` final aux 1 510 cibles dont l'arabizi finit par un « ? », sans rien
changer d'autre. Le même entraînement que le candidat, avec ces cibles, remplit
les quatre conditions fixées avant la mesure. Il ne perd plus aucun `؟` sur les
286 entrées avec un « ? » tapé, contre 25 (p < 0,001). Sur le texte propre, sans
compter les `؟`, aucune métrique ne change significativement, et l'écriture
phonétique ne revient pas.

**Quatrième étape, apprendre cinq fautes : non retenue.** Le même entraînement,
avec 68 926 copies bruitées par cinq types de fautes, améliore quatre d'entre
elles (p < 0,01). Une seule des quatre fautes jamais vues progresse, alors que la
règle en demandait deux : ce modèle reste candidat pour les fautes apprises, et
`questions` reste servi.

(article-limites)=
## Limites

- **Choix du modèle.** Les mélanges, puis les modèles suivants, ont été comparés
  sur les mêmes 678 phrases d'évaluation. Le mélange 3, puis `questions`, ont été
  choisis ainsi : leurs scores peuvent être optimistes. Il faudrait un nouveau jeu de test pour les confirmer.
- **Référence unique.** Une variante correcte compte comme une erreur. Les
  validations humaines pourraient, à terme, fournir d'autres références.
- **Représentativité.** TerjamaBench a été préparé par des annotateurs et ne
  provient pas de conversations réelles. Il contient peu de ponctuation et aucun
  emoji. Certaines variétés régionales ont peu de phrases.
- **Données surtout synthétiques.** Leurs régularités et leurs erreurs peuvent
  passer dans le modèle.
- **Peu d'entraînements répétés.** Seules deux configurations ont été entraînées
  avec deux graines. Pour l'une d'elles, la SA a varié de 1,5 point. Les intervalles
  ne tiennent pas compte de cette variation : les petits écarts de SA entre modèles
  sont donc à lire avec prudence.
- **Phrases longues.** Le modèle en rend très peu exactement comme la référence.
- **Licences.** NileChat est sous CC-BY-NC et CC-BY-ND, et certaines sources n'ont
  pas de licence affichée. Les données appariées et les poids restent privés tant
  que ces questions ne sont pas réglées.

## Conclusion

Sur ce jeu de test, un modèle au niveau des octets fait nettement mieux qu'une
baseline à dictionnaire et règles, et il peut être servi sur processeur avec une
validation humaine. Le modèle servi, `questions`, réduit le CER de la baseline de
46 %. Face au premier modèle servi, ses gains de CER et de WER sont établis, mais
pas celui de SA. Les corrections de données qui ont le plus aidé visaient un défaut
précis, mesuré directement : une écriture phonétique, des « ? » effacés. La
robustesse aux fautes non apprises et les phrases longues restent les principales
faiblesses. Plusieurs références humaines par phrase permettraient aussi de
mieux distinguer les erreurs des variantes acceptables.

## Reproductibilité

- **Code :** [dépôt GitHub](https://github.com/SouleymaneDiallo04/ByT5-Arabizi-Normalizer).
  Les versions de Transformers et des dépendances du service sont fixées, et les
  principaux tirages utilisent des graines définies. L'entraînement peut toutefois
  varier selon le matériel.
- **Modèle :** dépôt privé `sawti-nlp/byt5-arabizi-normalizer`. Le modèle servi,
  `questions`, est sur la branche `questions`, révision
  `2db23bae3449c6d55d086d8a2206f2c536ca2cd0`. Le mélange 3, point de départ des
  autres modèles, est à la révision `96a58601466f5aa0e72ba84ab418d8e4c0394e27`.
- **Données :** les scripts de construction sont publics. Certaines sources
  exigent une autorisation, et les fichiers appariés ne sont pas tous publiables
  ({doc}`reproduction <data/reproduction>`).
- **Mesures :** `python -m evaluation.evaluate` calcule les trois métriques d'un
  fichier de prédictions. Les intervalles, les écarts du {numref}`tab-ecarts` et
  les mesures par longueur et par région viennent de
  `python -m docs.figures.mesurer`, à partir de prédictions non publiées. Leurs
  agrégats sont dans `docs/figures/mesures.json`.
- **Figures :** `python -m docs.figures.tracer` redessine les figures. Un test
  vérifie qu'elles sont à jour et que les {numref}`tab-resultats` et
  {numref}`tab-ecarts` reprennent bien ces mesures.
- **Décisions :** le {doc}`journal <project/decisions>` décrit les expériences, y
  compris celles qui ont échoué et les corrections apportées ensuite.

## Références

```{footbibliography}
```
