# Journal des décisions

Le cahier des charges fixe les décisions d'arbitrage PO-01 à PO-06 et n'est plus
modifié. Ce journal consigne ce que la mesure a établi depuis, y compris les
résultats négatifs — une spécification dit ce qu'on fait, pas ce qu'on a essayé
sans succès, et c'est pourtant ce second registre qui explique le premier.

Chaque entrée dit ce qui a été décidé, sur quelle mesure, et ce que ça entraîne.
Les plus récentes d'abord.

---

## 14 décembre 2026 — La chaîne complète servant `questions` passe ses 21 contrôles

**Essai.** Images reconstruites depuis `8c19275`, avec `questions` en int8 et sa
calibration, plus l'application web. Pile lancée dans un projet d'essai séparé,
`docker compose -p byt5-essai`, sur le PC de Souleymane : Docker Desktop, machine
virtuelle de 4 Go et 8 processeurs. Le registre réel n'a pas été touché.

**Contrôles**, avec `python -m service.verifier_chaine --projet byt5-essai`,
désormais dans le dépôt : **21 réussis sur 21**, sur une pile vierge puis une
seconde fois sur la même pile. Ils couvrent :

- **le service** : révision `2db23ba`, int8, registre actif, sortie arabe avec
  confiance et identifiant, déterminisme, sortie d'une phrase identique seule ou
  dans un lot, `?` tapé rendu par `؟`, refus d'une phrase vide, trop longue ou
  d'un lot trop grand, documentation OpenAPI ;
- **l'application** : essai, validation en attente, confirmation, correction
  comptée au tableau de bord, polices locales ;
- **l'export** : la correction est exportée, et aucune phrase du test ;
- **la sécurité** : aucun jeton dans l'image, aucun conteneur lancé en
  administrateur ;
- **la panne** : base arrêtée, le service répond 503, puis il reprend.

**Latence** à travers l'API, sur 20 phrases envoyées une à une : médiane de 1,07 s,
90ᵉ percentile de 1,58 s et maximum de 1,73 s. Le service occupe 1,1 Go de mémoire.

**Défauts trouvés dans le script, pas dans la chaîne.** Le premier passage a
échoué sur l'export : la correction d'essai, « السلام عليكم ورحمة الله », est une
référence de TerjamaBench, et l'export l'a retirée à juste titre. Le deuxième
passage a montré deux autres défauts du script. Il cherchait la phrase sur la
seule première page de la file. Il proposait aussi une « correction » identique à
la sortie du modèle, que l'application refuse à juste titre. Le script a été
corrigé : il utilise une phrase absente du test et ajoute un mot à la sortie.

---

## 13 décembre 2026 — Mesure finale de `questions` en int8 (129 couches), calibration et robustesse

**Mesure faite une seule fois**, comme le prévoyait la règle. Version `0b89415`,
sur Kaggle, sans GPU, avec 2 fils de calcul, torch 2.12.1+cpu et transformers
5.20.2. En int8, les phrases sont décodées une à une, comme dans le service. Le
fp32 de cette mesure redonne à l'identique les 678 phrases de `byt5_questions.csv`.

| évaluation, 678 phrases | fp32 | int8, 129 couches |
|---|---:|---:|
| CER | 0,0915 | 0,0935 |
| WER | 34,3 % | 34,9 % |
| SA | 33,6 % | 34,2 % |
| taille | 1 199 Mo | 302 Mo |
| latence médiane, 2 fils | 0,989 s | 0,521 s |
| latence, 90ᵉ percentile | 1,759 s | 1,012 s |
| sorties coupées | 0 | 0 |

| int8 − fp32, bootstrap apparié | avec les `؟` | sans les `؟` |
|---|---:|---:|
| CER | +0,0020 [−0,0007 ; +0,0048] | **+0,0031 [+0,0004 ; +0,0057]** |
| WER | +0,6 [−0,4 ; +1,6] | +0,9 [+0,0 ; +1,9] |
| SA | +0,6 [−1,0 ; +2,2] | +0,4 [−1,2 ; +2,1] |

Phrases meilleures / pires que le fp32 : 83 / 84 (p = 1). Phrases exactes gagnées
/ perdues : 17 / 13 (p = 0,59).

**Verdict de la règle.** L'int8 ne dégrade pas significativement les phrases.
**La configuration à 129 couches est servie.** Sans les `؟`, son CER est toutefois
un peu plus haut, et l'écart est établi : environ 3 %, soit 0,003. Les autres
écarts ne sont pas établis. Le prix de la quantification est donc faible, mais
il n'est pas nul.

**Calibration.** `service/calibration.json` est remplacée par celle de
`questions` en int8 (`2db23ba:int8`). Elle porte sur 2 000 phrases du jeu de
développement (données `0d174f5`), avec un décodage phrase par phrase. Les
confiances vont de 0,8597 à 0,9979, sans aucune sortie incomplète. Corrélation
de Spearman entre confiance et justesse : +0,289. Le décile le moins sûr donne
un CER de 0,098 et 24,5 % de phrases exactes ; le plus sûr, 0,015 et 73,5 %.
**La confiance ordonne bien la relecture, mais ne garantit pas une sortie
juste.**

**Robustesse en int8.** Les bruits les plus nocifs sont les mêmes qu'en fp32 :
fautes de frappe, lettres allongées, voyelles omises et mots collés. Sur les
286 entrées d'évaluation avec un « ? » tapé, **aucun `؟` n'est perdu**, en int8
comme en fp32. Le mélange 3, servi jusqu'ici en int8, en perdait 7 (p = 0,016).

---

## 13 décembre 2026 — `questions` sera servi avec ses 129 couches en int8

**Mesure.** `python -m evaluation.quantification --choix`, version `a9b0ced`, sur
Kaggle, sans GPU, avec 2 fils de calcul, torch 2.12.1+cpu et transformers 5.20.2.
Ce sont les versions du service. Sur les 172 phrases du réglage, `questions`
(`2db23ba`) donne :

| configuration | couches | taille | CER | WER | SA | latence médiane | face au fp32 : meilleures / pires | exactes gagnées / perdues | sorties coupées |
|---|---:|---:|---:|---:|---:|---:|---|---|---:|
| fp32 | 0 | 1 199 Mo | 0,0945 | 32,5 % | 30,8 % | 0,951 s | | | 0 |
| int8 | 116 | 493 Mo | 0,0947 | 32,7 % | 30,2 % | 0,543 s | 4 / 6 (p = 0,75) | 0 / 1 (p = 1) | 0 |
| int8 | 129 | 302 Mo | 0,0912 | 32,2 % | 32,0 % | 0,525 s | 27 / 20 (p = 0,38) | 5 / 3 (p = 0,73) | 0 |

**Verdict de la règle.** Les deux configurations sont admises, et **129 est
retenue**, comme la règle le prévoyait. Son CER plus bas sur le réglage n'a pas
servi à choisir, et il n'est pas significatif. Les latences ont été mesurées sur
la même machine, à la suite : elles se comparent entre elles, pas à celles d'une
autre machine.

**Copie des poids vérifiée.** Relue sur processeur par `evaluation.predire_test`,
la copie Hugging Face de `questions` (`2db23ba`) redonne ses 850 prédictions avec
**0 différence** par rapport à `byt5_questions.csv`, écrit sur GPU à la fin de
l'entraînement. Le fp32 de cette mesure redonne aussi, à l'identique, les
172 phrases du réglage.

**Ce qui change.** `GROUPES_SERVIS` passe aux 129 couches, et `service/config.py`
pointe vers la révision de `questions`. Le fichier de calibration est encore
celui du mélange 3 : **le service refuse de démarrer jusqu'à la nouvelle
calibration**, et c'est voulu.

**Prochaine mesure, une seule fois** : les 129 couches contre le fp32 sur les 678
phrases d'évaluation, la calibration avec un décodage phrase par phrase, et la
robustesse en int8.

---

## 13 décembre 2026 — Second entraînement de `questions`, avec une autre graine : règle fixée avant le lancement

**But.** Un entraînement unique peut déplacer la SA de 1,5 point (entrée du
1er décembre). Ce second entraînement de `questions` estime cette variation pour
le modèle qui sera servi, et vérifie que la correction des « ? » tapés se
reproduit. Souleymane l'a demandé le 13 décembre.

**Entraînement.** Même cellule et même code (`e6e9dba`) que `questions`, avec
`GRAINE=142` : le script affiche la graine 143. Les données, le départ depuis le
mélange 3 et les 7 500 pas ne changent pas. Nom : `questions_g142`. Aucun de ses
résultats n'était connu au moment d'écrire cette entrée.

**Ce qu'il décide**, sur l'évaluation, avec `evaluation.verdict_entrainements
questions`, contre le modèle sans DODa-10K. Les deux modèles n'ont pas la même
graine.

- Si les quatre conditions sont remplies, **la correction est reproduite** avec
  une autre graine.
- Si la condition 1 échoue (« ? » tapés), la correction n'est pas reproduite.
  Ce résultat est signalé, et la décision de servir `questions` revient à
  Souleymane.
- Si une autre condition échoue, le résultat est signalé avec sa raison.

**Ce qu'il ne décide pas.** Le modèle servi reste `questions`, avec la graine 43.
Choisir entre deux graines d'après l'évaluation reviendrait à sélectionner sur le
test : ce choix n'est pas prévu. Les écarts entre `questions_g142` et `questions`
sont donnés, avec et sans les `؟`, comme mesure de la variation.

Si le checkpoint gardé n'est pas celui du pas 7 500, la comparaison qui décide se
fait au pas 7 500, et celle des modèles gardés sert de contrôle, comme pour les
entraînements précédents.

---

## 7 décembre 2026 — Règle du choix des couches int8 de `questions`, fixée avant toute mesure

**Copie des poids.** Branche `questions` du dépôt privé, révision
`2db23bae3449c6d55d086d8a2206f2c536ca2cd0`, copiée depuis la version Kaggle
379181363. Branche `bruit5`, révision `792972759da220536c809e6398a8bd73647f4f6a`,
copiée depuis la version 379181715. Pour chacune, la copie est complète, la
configuration et le tokenizer sont ceux du modèle sans DODa-10K, et l'empreinte
des poids diffère de celles de tous les autres modèles du dépôt. Les sorties de
la copie de `questions` restent à comparer à `byt5_questions.csv`.

**Question.** L'entrée du 30 novembre laissait ouvert le choix entre 116 et 129
couches quantifiées. Elle demandait de le faire sur le modèle à servir, avec les
trois métriques, le test du signe et le nombre de phrases coupées. Aucune mesure
int8 de `questions` n'existait au moment d'écrire cette règle.

**Mesure.** `python -m evaluation.quantification --choix`, sur les 172 phrases du
réglage, sur processeur, avec torch 2.12.1, la version du service. Le fp32, puis
les 116 et les 129 couches en int8, décodées une phrase à la fois comme dans le
service. Chaque phrase est comparée au fp32 du même modèle.

**Règle**, appliquée par `evaluation/choix_int8.py`. Une configuration est
**exclue** si, face au fp32 :

1. ses phrases sont significativement pires (plus de pires que de meilleures,
   test du signe, p < 0,05) ;
2. elle perd significativement des phrases exactes ;
3. elle coupe plus de sorties que le fp32 : une sortie est coupée quand le
   modèle atteint la longueur maximale sans terminer la séquence.

Parmi les configurations admises, **129 est préférée** : le cahier des charges
demande un modèle quantifié et rapide, et elle quantifie le plus. Si les deux
sont exclues, aucune n'est servie sans nouvelle décision. Le CER, le WER, la SA
et la latence sont donnés, sans servir à choisir : sur 172 phrases, quelques
sorties coupées suffisent à les déplacer (entrée du 30 novembre).

**Mesure finale.** La configuration retenue est mesurée **une seule fois** sur les
678 phrases d'évaluation, avec le fp32, de la même façon. Si elle y dégrade
significativement les phrases, ce résultat est signalé, et aucune autre
configuration n'est choisie sur l'évaluation. La décision de servir revient
alors à Souleymane.

---

## 7 décembre 2026 — `questions` sera servi, sans règles de sortie

**Décision de Souleymane**, prise après la comparaison ci-dessous. `questions`
remplacera le mélange 3 dans le service, **sans les deux règles de sortie**.
Ajouter ces règles au service resterait une décision à part.

**Pourquoi pas le modèle harmonisé**, qui a la SA brute la plus haute (34,2 %).
Comparaison exploratoire sur l'évaluation, avec les mêmes règles de sortie
appliquées aux deux modèles, `questions` contre le modèle harmonisé :

| | résultat |
|---|---|
| SA | 34,2 → 34,1 % : −0,1 [−1,8 ; +1,5] |
| SA sans les `؟` | −0,4 [−2,1 ; +1,2] |
| CER | −0,0022 [−0,0064 ; +0,0028] |
| WER | −0,9 [−1,9 ; +0,2] |
| phrases meilleures / pires | **80 / 53 (p = 0,024)** |
| « ? » tapés perdus, sur 286 | **12 → 0 (p < 0,001)** |
| sorties phonétiques, entrée en majuscules | **35 → 6 sur 440 (p < 0,001)** |

L'avance de SA du modèle harmonisé vient des règles que son entraînement intègre.
Avec ces mêmes règles, `questions` fait jeu égal. Avec une autre graine, la même
recette donne 33,6 %, et la règle sur la graine a conclu « non concluant ». Ce
modèle a aussi été entraîné avec DODa-10K, dont `questions` corrige les défauts.

**Ce qui reste à faire avant de servir `questions`** : copier ses poids sur le
dépôt privé et vérifier la copie ; choisir ses couches int8 et refaire la
calibration avec un décodage phrase par phrase ; mesurer sa robustesse en int8 ;
refaire les 20 vérifications Docker ; remplacer les chiffres du mélange 3 dans la
documentation.

---

## 7 décembre 2026 — `questions` est retenu : les « ? » tapés sont corrigés, sans recul ; `bruit5` reste candidat pour les fautes apprises

`evaluation.verdict_entrainements` a été lancé une seule fois pour chaque modèle,
sans modification (`f1fefb0`), dès que ses fichiers ont été reçus. Pour les deux
entraînements, le checkpoint gardé est celui du pas 7 500 : la comparaison qui
décide est donc la seule.

### `questions` contre le modèle sans DODa-10K : **retenu**

Pertes de validation : 0,1155 au départ, puis 0,1180, 0,1153 et 0,1146. Évaluation,
678 phrases, règles de sortie sur les deux modèles :

| condition | résultat | remplie |
|---|---|---|
| 1. « ? » tapés, 286 entrées | `؟` perdus 25 → **0** : 25 rétablis, 0 retiré (p < 0,001) | oui |
| 2. texte propre sans les `؟` | phrases 39 meilleures / 32 pires (p = 0,48), exactes 6 / 9 (p = 0,61) ; aucun intervalle du mauvais côté | oui |
| 3. latin | 0 sortie | oui |
| 4. questions probables | 1 `؟` retiré, 5 ajoutés (p = 0,22) | oui |

| sans les `؟` | sans DODa-10K | `questions` | écart, intervalle à 95 % |
|---|---:|---:|---:|
| CER | 0,0891 | 0,0884 | −0,0007 [−0,0026 ; +0,0012] |
| WER | 32,9 % | 32,6 % | −0,3 [−0,9 ; +0,2] |
| SA | 35,8 % | 35,4 % | −0,4 [−1,6 ; +0,6] |

Avec les `؟`, les écarts sont de −0,0007 [−0,0026 ; +0,0012] pour le CER, −0,3
[−0,9 ; +0,3] pour le WER et −0,6 [−1,8 ; +0,6] pour la SA : aucun n'est établi.
Sans règles de sortie, le modèle obtient un CER de 0,0915, un WER de 34,3 % et une
SA de 33,6 %.

**Contrôles hors de la règle**, qui ne changent pas le verdict :

- **réglage** : les 4 `؟` perdus sur 66 « ? » tapés sont tous rétablis. Le texte
  propre ne change pas (SA 31,4 → 31,4 %) ;
- **modèles précédents** : `questions` ne perd plus aucun `؟` tapé, contre 7 pour
  le mélange 3 servi en int8 (p = 0,016) et 8 pour `cbc759e` (p = 0,008) ;
- **écriture phonétique** : sur l'évaluation, elle ne revient pas. Les sorties
  phonétiques passent de 8 à 8 sur 394 entrées avec majuscule initiale, de 7 à 6
  sur 440 avec l'entrée en majuscules, et de 7 à 9 sur 440 phrases propres
  (p = 0,5) ;
- **autres bruits**, contre le modèle sans DODa-10K : aucun ne se dégrade
  significativement. Trois progressent avec p < 0,05 : les emojis (68 phrases
  meilleures contre 45 pires), les mots collés (71 contre 47) et le mot coupé
  (87 contre 61). Aucun ne résiste à une correction pour les comparaisons
  multiples ;
- **contre le mélange 3**, règles de sortie sur les deux modèles : CER −0,0107
  [−0,0166 ; −0,0047], WER −4,3 [−5,8 ; −2,9] et SA +1,6 [−0,3 ; +3,5].
  **Contrairement au modèle sans DODa-10K (+2,2 [+0,4 ; +4,0]), son gain de SA
  face au modèle servi n'est plus établi.** Une partie de cette différence peut
  venir des `؟` justes que les références omettent. Sans les `؟`, le gain reste
  de +1,6 [−0,1 ; +3,5] ; la variation due à la graine atteint 1,5 point.

### `bruit5` contre `questions` : **candidat pour les fautes apprises**

Pertes de validation : 0,1155 au départ, puis 0,1164, 0,1135 et 0,1130. Ses sorties
se comparent à celles de `questions`, puisque ce modèle est retenu.

| condition | résultat | remplie |
|---|---|---|
| 1. texte propre, avec les `؟` | phrases 47 meilleures / 62 pires (p = 0,18), exactes 7 / 13 (p = 0,26) ; 1 sortie en latin | oui |
| 2. fautes apprises, au moins 4 sur 5 | 4 sur 5 | oui |
| 3. fautes neuves, au moins 2 sur 4, aucune dégradée | 1 sur 4, aucune dégradée | **non** |
| garde-fous | « ? » tapés 0 → 0 ; questions probables 3 retirés, 7 ajoutés (p = 0,34) | oui |

| faute, évaluation | phrases | meilleures / pires | p | SA, `questions` → `bruit5` |
|---|---:|---:|---:|---:|
| faute de frappe (apprise) | 670 | 134 / 73 | < 0,001 | 8,8 → 12,5 % |
| voyelles omises (apprise) | 659 | 110 / 72 | 0,006 | 16,2 → 17,8 % |
| mots collés (appris) | 522 | 156 / 58 | < 0,001 | 12,1 → 16,5 % |
| consonne oubliée (apprise) | 670 | 83 / 68 | 0,25 | 5,2 → 6,7 % |
| lettre voisine (apprise) | 670 | 163 / 91 | < 0,001 | 3,7 → 11,2 % |
| lettre ajoutée (neuve) | 670 | 152 / 81 | < 0,001 | 6,0 → 11,9 % |
| mot coupé (neuf) | 670 | 115 / 122 | 0,70 | 6,0 → 6,7 % |
| voyelle changée (neuve) | 670 | 71 / 65 | 0,67 | 19,6 → 20,1 % |
| voisine QWERTY (neuve) | 655 | 90 / 83 | 0,65 | 2,9 → 4,7 % |

Texte propre, avec les `؟` : CER −0,0002 [−0,0052 ; +0,0035], WER +0,6 [−0,2 ; +1,3]
et SA −0,9 [−2,2 ; +0,4]. Aucun écart n'est établi, mais les trois vont dans le
sens d'une petite perte sur le texte propre.

**Lecture.** Comme le premier modèle bruité, `bruit5` corrige surtout les fautes
qu'il a apprises. Sur les fautes neuves, seule la lettre ajoutée progresse, ce
qui ressemble le plus aux fautes apprises. **Il ne peut donc pas être présenté
comme plus robuste en général.** Hors de la règle, il fait aussi moins bien avec
les emojis (54 phrases meilleures contre 80 pires, p = 0,030). L'écriture
phonétique ne change pas significativement (p ≥ 0,5).

### Décision

**`questions` devient le modèle de référence et le candidat à servir.** Il garde
les gains du modèle sans DODa-10K et corrige les « ? » tapés. `bruit5` n'est pas
servi : il reste sur Kaggle et pourrait l'être plus tard, comme variante pour
les textes avec beaucoup de fautes de frappe. Ce choix demanderait une nouvelle
décision. Avant de servir `questions`, il reste à :

1. copier ses poids sur le dépôt privé et vérifier que la copie redonne
   `byt5_questions.csv` ;
2. choisir ses couches int8, refaire la calibration avec un décodage phrase par
   phrase, mesurer sa robustesse en int8, puis refaire les 20 vérifications Docker ;
3. si le quota le permet, l'entraîner une seconde fois avec une autre graine, pour
   estimer la variation de ses résultats.

---

## 7 décembre 2026 — `questions` et `bruit5` lancés, verdicts programmés avant les résultats

**Lancement.** Les deux entraînements ont été lancés le 7 décembre sur Kaggle, avec
la version `e6e9dba` du code, quand le quota a été renouvelé. Aucun de leurs
résultats n'était connu au moment d'écrire cette entrée.

**Outil.** `python -m evaluation.verdict_entrainements` applique les deux règles
du plan, telles qu'elles sont écrites dans les entrées du 1er et du 2 décembre,
sans les modifier. Il calcule la comparaison qui décide et, si un checkpoint gardé
n'est pas le dernier, celle de contrôle. Il applique aussi la dépendance entre les
deux verdicts : si `questions` n'est pas retenu à cause de sa seule condition 1,
`bruit5` est aussi comparé au modèle sans DODa-10K.

**Trois précisions de lecture**, qui ne rendent aucune règle plus facile à remplir :

- une faute « progresse » si elle compte plus de phrases meilleures que pires,
  avec p < 0,05 ; elle « se dégrade » dans le cas inverse. Comme pour les
  entraînements bruités précédents, les fautes se comparent sans règles de
  sortie, sur les mêmes entrées pour les deux modèles ;
- pour `bruit5`, la condition sur le texte propre se mesure avec les `؟` et les
  règles de sortie, comme dans sa règle du 30 novembre ;
- si le verdict de `questions` est « non concluant », il ne compte pas comme un
  échec de la seule condition 1 : `bruit5` n'est alors pas retenu.

**Essais avant les résultats.** Sur des comparaisons déjà publiées, l'outil
redonne les chiffres du journal : modèle sans DODa-10K contre `cbc759e`, ou
premier modèle bruité contre `cbc759e`. Il s'arrête si une faute de la règle
manque dans les fichiers.

---

## 2 décembre 2026 — Le « ? » tapé effacé et le recul phonétique ne viennent pas de la graine ; règle de `questions` resserrée

**Mesure.** Le test de robustesse a été refait avec `temoin_g142` et
`harmonise_g142`, au pas 7 500, en fp32. Sur les 286 entrées d'évaluation dont la
ponctuation répétée contient un « ? » (`evaluation.questions_tapees`) :

| modèle | DODa-10K à l'entraînement | `؟` perdus |
|---|---|---:|
| `cbc759e` | oui | 8 |
| `temoin_g142` | oui | 9 |
| harmonisé | oui | 12 |
| `harmonise_g142` | oui | 12 |
| **sans DODa-10K** | **non** | **25** |

D'une graine à l'autre, les mêmes données font perdre 8 puis 9 `؟` aux témoins et
12 puis 12 aux modèles harmonisés : 4 retirés et 3 rétablis entre les témoins
(p = 1), 5 et 5 entre les modèles harmonisés (p = 1). Face au second témoin, le
modèle sans DODa-10K retire toujours 18 `؟` et en rétablit 2 (p < 0,001). **Cette
perte vient donc du retrait de DODa-10K, et non de la graine.** Elle concorde avec
le défaut trouvé dans DODa-audio (entrée du 1er décembre).

**L'écriture phonétique recule aussi face au second témoin**, sur les entrées
bruitées du critère de la règle : de 37 à 8 sorties sur 394 avec la majuscule
initiale, et de 43 à 7 sur 440 avec l'entrée en majuscules. Aucune n'y arrive
(p < 0,001). Entre les deux témoins, les écarts ne sont pas significatifs : 42 → 37
(9 quittent, 4 arrivent, p = 0,27) et 39 → 43 (2 quittent, 6 arrivent, p = 0,29).

**Bruits, face au second témoin.** La comparaison n'avait pas été prévue. Elle
refait les mesures de l'entrée du 1er décembre avec l'autre témoin :

- **`kh` écrit `5`** : le gain se retrouve, 23 phrases meilleures contre 7 pires
  (p = 0,005), comme contre `cbc759e` ;
- **lettres allongées** : le sens s'inverse, 82 meilleures contre 112 pires
  (p = 0,037), au lieu de 114 contre 76. Ce bruit varie donc avec la graine, et
  aucun des deux résultats ne peut être attribué au retrait de DODa-10K ;
- **majuscule initiale** (105 contre 67, p = 0,005), **tout en majuscules** (98
  contre 68, p = 0,024) et **faute de frappe** (103 contre 75, p = 0,043) : gains
  face au second témoin. Contre `cbc759e`, ils n'étaient pas significatifs.

Aucune de ces valeurs de p n'est corrigée pour les 14 bruits.

### Règle de `questions` resserrée avant le lancement

Comme prévu, la règle a été relue avec cette mesure. Elle devient plus stricte. La
condition 1 demande désormais aussi que **le modèle ne perde pas plus de 12 `؟`**
sur ces 286 entrées. C'est le plus grand nombre observé avec les quatre modèles
entraînés avec DODa-10K. Il ne suffit donc plus que la correction fasse mieux que
le modèle sans DODa-10K : elle doit revenir au niveau de ces quatre modèles. Les
autres conditions ne changent pas. Aucun des deux entraînements n'était lancé.

---

## 1er décembre 2026 — Harmonisation non concluante, et une graine suffit à déplacer la SA de 1,5 point

**Verdict de la règle : non concluant. L'harmonisation n'est pas retenue.**
`evaluation.verdict_graine` a été lancé une seule fois, sans modification, après
réception des quatre fichiers de prédictions (version `80ca0a3`). Évaluation, 678
phrases, règles de sortie sur les deux modèles, `harmonise_g142` contre
`temoin_g142` :

| | pas 7 500, décide | modèles gardés (pas 5 000), contrôle |
|---|---:|---:|
| CER | 0,0946 → 0,0955 : +0,0009 [−0,0021 ; +0,0038] | 0,0946 → 0,0953 : +0,0007 [−0,0026 ; +0,0040] |
| WER | 35,4 → 35,5 % : +0,1 [−0,8 ; +1,0] | 35,2 → 35,1 % : −0,1 [−1,2 ; +1,2] |
| **SA** | **34,2 → 33,6 % : −0,6 [−1,9 ; +0,7]** | **33,3 → 34,7 % : +1,3 [+0,0 ; +2,8]** |
| SA sans les `؟` | −0,1 [−1,5 ; +1,0] | +1,0 [−0,1 ; +2,4] |
| sorties en latin | 0 → 1 | 0 → 1 |
| `؟`, questions probables | 2 retirés, 4 ajoutés (p = 0,69) | 11 retirés, 1 ajouté (p = 0,006) |
| issue | gain non reproduit | non retenu : perte de `؟` ; issue du tableau : non concluant |

Les deux issues diffèrent : la règle impose donc « non concluant ». **Quelle que
soit la comparaison, l'harmonisation n'est pas confirmée**, et elle n'est pas
ajoutée aux entraînements suivants. Aucune troisième graine ne sera lancée. Les
règles de sortie ne sont pas concernées. Ce résultat ne prouve pas que
l'harmonisation n'a aucun effet.

**Écarts entre graines**, donnés sans servir à décider. Pas 7 500, graine 143
contre graine 43, règles de sortie sur les deux modèles :

| | témoins, mêmes données | modèles harmonisés, mêmes données |
|---|---:|---:|
| CER | 0,0938 → 0,0946 : +0,0008 [−0,0016 ; +0,0033] | 0,0934 → 0,0955 : +0,0021 [−0,0007 ; +0,0049] |
| WER | 35,6 → 35,4 % : −0,2 [−1,1 ; +0,7] | 34,8 → 35,5 % : +0,7 [−0,1 ; +1,6] |
| **SA** | **32,7 → 34,2 % : +1,5 [+0,1 ; +2,9]** | 34,2 → 33,6 % : −0,6 [−2,1 ; +0,9] |
| SA sans les `؟` | +0,4 [−0,7 ; +1,8] | −0,7 [−2,1 ; +0,6] |
| `؟`, questions probables | **11 retirés, 2 ajoutés (p = 0,022)** | 4 retirés, 1 ajouté (p = 0,38) |

**Changer la seule graine suffit pour que la SA des témoins varie de 1,5 point, avec
un intervalle qui ne contient pas 0**, autant que le gain de la première paire
harmonisée. Sans les `؟`, cet écart n'est plus que de 0,4 point et n'est plus
établi : **une grande partie vient des `؟`**, que les références omettent souvent.
La SA sans les `؟` sera donc toujours donnée à côté de la SA. L'intervalle et le test du signe comparent les sorties de deux modèles
donnés sur un échantillon de phrases. **Ils n'incluent pas la variation d'un
entraînement à l'autre** : un écart « établi » montre que ces deux modèles
diffèrent, pas que le changement testé en est la cause. Deux paires ne suffisent
pas pour bien estimer cette variation.

### Ce que cela change pour le modèle sans DODa-10K

Son verdict suit la règle fixée avant la mesure et ne change pas, mais **la cause de
ses effets doit être réexaminée**. Les comparaisons suivantes sont exploratoires.
Elles ajoutent le second témoin, `temoin_g142` au pas 7 500, qui n'existait pas au
moment du verdict.

| effet du modèle sans DODa-10K | contre `cbc759e` (graine 43) | contre `temoin_g142` (graine 143) | conclusion |
|---|---|---|---|
| écriture phonétique, sorties propres sur 440 | 20 → 7 (p < 0,001) | 21 → 7 (p < 0,001) | **tient contre les deux témoins** |
| WER | −1,3 [−2,4 ; −0,3] | −1,2 [−2,4 ; +0,0] | même sens, établi contre un seul |
| WER sans les `؟` | −1,1 [−2,2 ; −0,2] | −1,3 [−2,4 ; −0,1] | établi contre les deux |
| SA | +1,9 [+0,3 ; +3,5] | +0,4 [−1,2 ; +2,1] | **non confirmé** |
| CER | −0,0019 [−0,0059 ; +0,0029] | −0,0027 [−0,0069 ; +0,0022] | non établi |
| `؟`, questions probables (113) | 10 retirés, 1 ajouté (p = 0,012) | 4 retirés, 4 ajoutés (p = 1) | **non confirmé** |

- **L'écriture phonétique recule nettement.** Entre les deux témoins, l'écart est
  négligeable : 20 puis 21 sorties, 1 la quitte et 2 y arrivent (p = 1). Entre
  chaque témoin et le modèle sans DODa-10K, 13 ou 14 la quittent et aucune n'y
  arrive. C'est l'effet recherché, et le mieux soutenu. Le modèle sans DODa-10K n'a
  toutefois été entraîné qu'une fois.
- **Le gain de SA contre `cbc759e` ne peut pas être attribué au retrait de
  DODa-10K.** Le second témoin obtient presque la même SA.
- **La baisse des `؟` absents de l'entrée non plus.** Avec les mêmes données que
  `cbc759e`, `temoin_g142` termine lui aussi 44 des 113 questions probables par un
  `؟`, comme le modèle sans DODa-10K, contre 53 pour `cbc759e`.
- **Les « ? » tapés effacés restent à vérifier.** La perte, 19 retirés contre 2
  rétablis, est aussi mesurée contre le seul `cbc759e`. Il faut faire la même mesure
  avec `temoin_g142` pour savoir si elle vient du retrait de DODa-10K ou de la
  graine. Cela ne change pas le défaut trouvé dans DODa-audio.

**Contre le mélange 3, le modèle servi**, règles de sortie sur les deux modèles :

| modèle | CER | WER | SA |
|---|---:|---:|---:|
| `cbc759e` | −0,0081 [−0,0130 ; −0,0037] | −2,7 [−4,1 ; −1,4] | +0,3 [−1,5 ; +2,1] |
| `temoin_g142` | −0,0073 [−0,0124 ; −0,0029] | −2,8 [−4,2 ; −1,6] | +1,8 [+0,1 ; +3,5] |
| `harmonise_g142` | −0,0064 [−0,0116 ; −0,0017] | −2,7 [−4,1 ; −1,4] | +1,2 [−0,4 ; +2,9] |
| **sans DODa-10K** | **−0,0100 [−0,0159 ; −0,0041]** | **−4,0 [−5,5 ; −2,6]** | +2,2 [+0,4 ; +4,0] |

**Les gains de CER et de WER contre le modèle servi sont établis pour les quatre
modèles.** Celui de SA est toujours positif, mais son intervalle exclut 0 pour deux
modèles seulement. Avec un seul entraînement, l'ampleur du gain de SA du modèle
sans DODa-10K est incertaine.

### Conséquences pour la suite

- Un écart de SA de 1 à 2 points entre deux entraînements uniques ne suffit pas à
  attribuer un gain. Les prochains verdicts devront surtout reposer sur **l'effet
  visé et mesuré directement** : écriture phonétique, fautes de frappe, « ? » tapés.
- Le garde-fou sur les `؟` ne distingue pas un vrai recul de l'effet de la graine :
  il refuserait `temoin_g142` contre `cbc759e` (p = 0,022). **Il n'est pas assoupli
  après coup.** Il protège contre un recul du modèle, mais n'en donne pas la cause.

**Copies des poids vérifiées.** Relues sur Kaggle, les copies Hugging Face du
modèle harmonisé (`49e6f29`) et du modèle sans DODa-10K (`a1c213c`) redonnent leurs
fichiers de prédictions : **0 différence sur 850 pour chacune**.

---

## 1er décembre 2026 — Le modèle retenu efface plus souvent un « ? » tapé : cause trouvée dans DODa-audio

**Constat.** Quand l'entrée contient un « ? » tapé, le modèle doit écrire un `؟`.
Le tableau de robustesse ne pouvait pas voir cette perte : pour le bruit
« ponctuation répétée », il compare les sorties sans ponctuation. Sur les entrées
de ce bruit qui contiennent un « ? » (`???`, `?!`…), sans règles de sortie :

| évaluation, 286 entrées | `؟` perdus par l'autre modèle | perdus sans DODa-10K | retirés / rétablis |
|---|---:|---:|---|
| contre `cbc759e`, son témoin | 8 | **25** | 19 / 2 (p < 0,001) |
| contre le mélange 3, servi (int8) | 7 | **25** | 20 / 2 (p < 0,001) |
| contre le modèle harmonisé | 12 | **25** | 16 / 3 (p = 0,004) |

Les modèles sont en fp32, sauf le mélange 3 : contre lui, l'écart mêle donc aussi
l'effet de la quantification. Le réglage va dans le même sens contre les trois :
0 perte sur 66 contre 4, sans être significatif (4 / 0, p = 0,125). Sur les phrases
propres de l'évaluation, 32 ont un « ? » tapé. Contre `cbc759e`, le modèle en rend
30 comme lui, avec 1 `؟` retiré et 1 rétabli. Cette mesure a été faite après le
verdict et **ne change pas celui-ci**. Contre `cbc759e`, son résultat résiste à une
correction pour les 14 bruits (seuil 0,0036). **C'est un recul réel, aussi par
rapport au modèle servi : il doit être traité avant de servir ce modèle.**

**Cause probable.** Lignes de `train_v3.csv` dont l'arabizi contient un « ? » :

| source | lignes avec « ? » | `؟` gardé en arabe |
|---|---:|---:|
| `daa-pairs` | 4 695 | 100 % |
| `doda_synthetic` | 3 112 | 100 % |
| **DODa-audio-V3** | 1 702 | **12,0 %** |
| DODa-10K | 1 676 | 99,1 % |
| `moul_sout` | 291 | 99,7 % |
| DODa-audio | 19 | 0 % |

Dans les 500 000 premières lignes de NileChat, le signe est gardé 99,99 % du temps.
**Les deux versions de DODa-audio apprennent donc au modèle à effacer le signe
tapé** : 1 516 des 1 533 lignes en défaut en viennent. DODa-10K a souvent le même
arabizi, mais garde presque toujours le signe. La retirer a donc pu supprimer un
contrepoids. **Cette explication reste à prouver : c'est ce que teste l'expérience
proposée plus bas.**

**Hypothèse précédente corrigée.** L'entrée sur le modèle sans DODa-10K supposait
que cette source apprenait à écrire le `؟`. Pour les `؟` **absents de l'entrée**,
les données ne vont pas dans ce sens : elle n'en ajoute que 10 sur 7 768 lignes
sans « ? ». C'est surtout `doda_synthetic` qui apprend cet ajout, avec 3 389 lignes
sur 56 942. La baisse des `؟` ajoutés aux questions sans « ? » n'est donc pas
expliquée. La correction ci-dessous ne vise que les « ? » tapés.

**Correction préparée.** `python -m donnees.restaurer_questions` ajoute le `؟`
final d'une cible si l'arabizi finit par un « ? », si la cible n'a ni « ? » ni `؟`
et si elle ne finit pas par une autre ponctuation. Un « ? » au milieu d'une phrase
est laissé, car sa place en arabe n'est pas connue. Sur `train_sans_doda10k.csv` :

- **1 510 cibles changent** (DODa-audio-V3 1 490, DODa-audio 19, `doda_synthetic` 1),
  uniquement par l'ajout du `؟` final. Parmi les 9 816 lignes avec un « ? », 99,9 %
  ont maintenant un `؟`, contre 84,5 % ;
- 85 lignes d'entraînement ont été lues : 45 au hasard parmi les 1 525 qui
  finissent par un « ? » sans avoir de `؟`, avant la correction, et 40 au hasard
  parmi les 604 cibles corrigées sans mot interrogatif reconnu. L'ajout est fidèle
  au signe tapé dans les 85 ;
- les lignes, leur ordre et leur arabizi ne changent pas. Le tirage du mélange
  dépend du nombre de lignes et de la graine : il reste donc le même. Le bruit
  « cinq » donne les mêmes 298 786 entrées, dans le même ordre ; 1 953 cibles y
  changent, copies comprises.

Ni le dev ni les données publiées ne sont modifiés. Ce jeu de dev a aussi ce
défaut : 13 de ses 446 lignes avec un « ? » n'ont pas de `؟`. Sa perte pénalise donc
légèrement le modèle corrigé sur ces lignes.

**Outils.** `evaluation.questions_tapees` refait la mesure ci-dessus.
`evaluation.verdict_graine` applique la règle sur la graine. Écrit et testé avant
de lire les prédictions de `g142`, il redonne les chiffres déjà publiés des
modèles harmonisé et sans DODa-10K contre `cbc759e`. Le garde-fou y prime sur les
autres issues, avec une précision : si la SA est égale ou en baisse, l'absence de
gain sans les `؟` ne change pas l'issue « gain non reproduit ». Dans les deux cas,
l'harmonisation n'est pas retenue.

### Plan des deux prochains entraînements

**Accepté par Souleymane le 1er décembre, avant tout lancement.** Les deux
entraînements commenceront le samedi 5 décembre, quand le quota Kaggle sera
renouvelé. Une seule variable change à chaque étape :

| modèle | base | comparé à |
|---|---|---|
| `questions` | `train_sans_doda10k.csv`, questions restaurées | modèle sans DODa-10K (`a1c213c`) |
| `bruit5` | la base de `questions`, plus le bruit « cinq » | `questions` |

Les deux peuvent être entraînés en même temps. Si les deux sont retenus, `bruit5`
contient déjà les deux corrections, sans troisième entraînement. Si
l'harmonisation est confirmée, elle devra être mesurée à part sur la nouvelle
base, comme prévu.

**Règle pour `questions`**, sur l'évaluation, au pas 7 500, contre le
modèle sans DODa-10K. Le modèle est retenu si :

1. **« ? » tapés** : avec `evaluation.questions_tapees`, les `؟` rétablis dépassent
   significativement les `؟` retirés (p < 0,05), et le modèle ne perd pas plus de
   12 `؟` sur les 286 entrées (précision du 2 décembre) ;
2. **texte propre, sans compter les `؟`** (`evaluation.questions`, règles de sortie
   sur les deux modèles) : ni les phrases ni les phrases exactes ne se dégradent
   significativement, et aucun intervalle de CER, WER ou SA n'est entièrement du
   mauvais côté. Les `؟` sont exclus parce que les références en omettent : en
   écrire davantage, à juste titre, peut faire baisser le score. Les métriques
   avec les `؟` seront aussi données ;
3. au plus 2 sorties contiennent du latin ;
4. **questions probables** : les `؟` retirés ne dépassent pas significativement les
   `؟` ajoutés.

Si le checkpoint gardé n'est pas celui du pas 7 500, la comparaison des modèles
gardés sert de contrôle. Si elle mène à une autre décision, le résultat est non
concluant et `questions` n'est pas retenu.

**Pour `bruit5`**, la règle du second entraînement bruité ne change pas, sauf le
témoin, qui devient `questions`. Une condition s'ajoute : **avec
`evaluation.questions_tapees`, les `؟` retirés ne dépassent pas significativement
les `؟` rétablis.** Si `questions` n'est pas retenu :

- parce que seule la condition 1 manque, `bruit5` doit remplir sa règle contre
  `questions` **et** contre le modèle sans DODa-10K ;
- pour toute autre raison, `bruit5` n'est pas retenu et devra être refait sans la
  correction.

**Relecture prévue avant le lancement.** Les « ? » tapés effacés seront d'abord
mesurés avec `temoin_g142`, pour connaître l'effet de la graine (entrée sur la
graine). La règle pourra alors devenir plus stricte, mais pas plus souple. Tout
changement sera écrit ici avant de lancer les entraînements.

**Contrôles dans la cellule d'entraînement.** Elle s'arrête avant l'entraînement si
elle ne trouve pas 229 860 lignes, 1 510 cibles corrigées, la bonne taille pour la
base (229 860 pour `questions`, 298 786 pour `bruit5`) et 960 000 lignes dans le
mélange. Si le modèle gardé n'est pas celui du pas 7 500, elle mesure aussi les
prédictions et la robustesse de ce dernier.

---

## 1er décembre 2026 — La paire `g142` est complète, contrôles fixés avant de lire ses prédictions

**Constat.** `harmonise_g142` est terminé : 960 000 paires, dont 13 905 changées
pour « ف ال » et 3 327 pour la virgule, graine 143, perte de départ 0,1155,
7 500 pas. Ce sont les valeurs attendues. **Comme son témoin, il a gardé le
checkpoint du pas 5 000 :**

| entraînement | pertes aux pas 2 500, 5 000 et 7 500 | checkpoint gardé |
|---|---|---|
| `temoin_g142` | 0,1174 ; 0,1148 ; 0,1150 | 5 000 |
| `harmonise_g142` | 0,1184 ; 0,1162 ; 0,1163 | 5 000 |

Les deux comparaisons de la règle se font donc chacune à nombre de pas égal :
7 500 contre 7 500 pour celle qui décide, 5 000 contre 5 000 pour le contrôle.
La règle et le garde-fou sur les `؟` ne changent pas.

**Choix déjà déterminé, si le gain est confirmé.** Au pas 7 500, la perte est de
0,1163 pour `harmonise_g142` et de 0,1168 pour le modèle harmonisé de la première
paire. La règle retient donc `harmonise_g142`, au pas 7 500.

**Contrôles avant toute mesure.** Aucune prédiction de la nouvelle paire n'a été
lue au moment d'écrire ceci. Pour chacun des deux modèles :

1. les poids du modèle gardé doivent être ceux de `checkpoint-5000`, comparés par
   leur empreinte SHA-256. En rechargeant le meilleur checkpoint, `transformers` a
   signalé deux matrices de plongements absentes. C'est attendu si elles sont
   partagées avec une autre ; l'empreinte vérifie que les poids enregistrés n'ont
   pas été mélangés à ceux du pas 7 500. Jusqu'ici, le checkpoint gardé était
   toujours le dernier : ce cas ne s'était pas présenté ;
2. relire le modèle gardé avec `evaluation.predire_test` doit redonner les 850
   prédictions écrites par l'entraînement, à l'identique.

Si l'un de ces contrôles échoue, **aucune comparaison n'est faite tant que la
cause n'est pas trouvée**, et elle est notée ici avant de lire les métriques. La
même relecture vérifie la copie du modèle harmonisé de la première paire
(`49e6f29`) avec `byt5_harmonise.csv`, et celle du modèle sans DODa-10K avec son
fichier.

**Contrôles réussis**, sur Kaggle, avec des GPU T4. Aucune prédiction de `g142`
n'avait été lue à ce moment, et `evaluation.verdict_graine` était déjà publié
(`9460db8`).

| contrôle | `temoin_g142` | `harmonise_g142` |
|---|---|---|
| poids gardés identiques à `checkpoint-5000` | oui | oui |
| poids gardés identiques à `checkpoint-7500` | non, comme attendu | non, comme attendu |
| relecture du modèle gardé | 0 différence sur 850 | 0 différence sur 850 |
| checkpoint relu pour la comparaison qui décide | pas 7 500 vérifié | pas 7 500 vérifié |

`evaluation.predire_test` redonne donc exactement le décodage de l'entraînement, et
le rechargement n'a pas mélangé les poids des deux checkpoints. Avec la copie du
modèle sans DODa-10K (`a1c213c`), les métriques propres affichées par le test de
robustesse sont celles déjà publiées : CER 0,0923, WER 34,6 % et SA 34,1 % sur
l'évaluation. La comparaison phrase par phrase des deux copies reste à faire.

**Témoin du second entraînement bruité.** Les fautes de `neufs` et de `neufs2` ont
aussi été mesurées avec cette copie. Les quatre fautes de `neufs2` la dégradent
toutes significativement, sur le réglage comme sur l'évaluation (p < 0,001) :
elles restent donc utiles pour juger `bruit5`. Si le plan proposé est accepté,
`questions` devra être mesuré de la même façon.

---

## 1er décembre 2026 — Sans DODa-10K : le modèle est retenu, mais une partie du gain de SA vient des `؟`

**Question.** DODa-10K apprend au modèle une seconde façon d'écrire (journal du
30 novembre). La retirer de l'entraînement corrige-t-il ce défaut sans en créer
d'autres ?

**Entraînement.** Même protocole que le témoin `cbc759e`, sans les 9 444 lignes de
DODa-10K : il en reste 229 860. Les lignes retirées changent aussi le tirage des
autres sources du mélange, dont la taille reste de 960 000. Perte de départ 0,1155,
puis 0,1180, 0,1159 et 0,1144 : le dernier checkpoint est gardé, au pas 7 500,
comme pour le témoin. Graine 43, celle du témoin.

**Verdict selon la règle fixée avant la mesure**, contre `cbc759e`, règles de
sortie sur les deux modèles, en fp32 :

| condition | résultat | remplie |
|---|---|---|
| 1. texte propre, évaluation | phrases meilleures / pires 83 / 52 (p = 0,010), exactes gagnées / perdues 22 / 9 (p = 0,029) ; aucun intervalle du mauvais côté | oui |
| 2. au plus 2 phrases en latin | 0 | oui |
| 3. registre, majuscule initiale | sorties phonétiques 42 → 8 sur 394 ; 34 la quittent, 0 y arrive (p < 0,001) | oui |
| 3. registre, tout en majuscules | 39 → 7 sur 440 ; 32 la quittent, 0 y arrive (p < 0,001) | oui |
| 4. questions, réglage | 1 `؟` perdu sur 7, `achno smit lwalida dyalak` | oui |

La condition 3 a été mesurée sans les règles de sortie, puis avec elles : les
nombres sont identiques.

**Le modèle est retenu. Il devient le témoin, et DODa-10K sort des entraînements
suivants.** Elle reste dans le corpus publié en interne.

| contre `cbc759e`, règles des deux côtés | `cbc759e` | sans DODa-10K | écart, intervalle à 95 % |
|---|---:|---:|---:|
| évaluation : CER | 0,0938 | 0,0919 | −0,0019 [−0,0059 ; +0,0029] |
| évaluation : WER | 35,6 % | 34,2 % | **−1,3 point [−2,4 ; −0,3]** |
| évaluation : SA | 32,7 % | 34,7 % | +1,9 point [+0,3 ; +3,5] |
| réglage : CER | 0,0945 | 0,0955 | +0,0010 [−0,0086 ; +0,0091] |
| réglage : WER | 32,4 % | 32,7 % | +0,3 point [−2,5 ; +2,6] |
| réglage : SA | 32,0 % | 31,4 % | −0,6 point [−4,1 ; +2,9] |

Le réglage, 172 phrases, ne confirme pas ces gains, sans les contredire non plus.

**Le gain de SA est en partie un effet des `؟`.** Vérification ajoutée après ce
verdict. Parmi les 22 phrases exactes gagnées, 5 ne différaient que par la
ponctuation. Sur l'évaluation, parmi les questions probables d'après leur
traduction anglaise, le modèle retire 10 `؟` et en ajoute 1 (p = 0,012). Sur les
10 retirés, 9 manquaient dans la référence. Ces suppressions peuvent donc
améliorer le score tout en dégradant la sortie. Avec ce modèle, 44 des 113
questions probables finissent par `؟`, contre 53 avec `cbc759e` et 28 dans la
référence. La condition 4, sur 7 phrases du réglage, ne pouvait pas détecter ce
recul.

`python -m evaluation.questions` refait la mesure sans aucun `؟` :

| évaluation, sans les `؟`, contre `cbc759e` | écart, intervalle à 95 % | établi |
|---|---:|---|
| sans DODa-10K : CER | −0,0014 [−0,0053 ; +0,0034] | non |
| sans DODa-10K : WER | **−1,1 point [−2,2 ; −0,2]** | **oui** |
| sans DODa-10K : SA | +1,0 point [−0,4 ; +2,5] | **non** |
| harmonisé : SA | +1,0 point [−0,1 ; +2,4] | **non** |

Sans les `؟`, le modèle sans DODa-10K garde 75 phrases meilleures contre 51 pires
(p = 0,040), et 17 phrases exactes gagnées contre 10 perdues (p = 0,25). **Contre
`cbc759e`, le gain de SA n'est donc pas établi une fois les `؟` mis de côté. Le
gain de WER et le recul de l'écriture phonétique le sont.** L'entrée sur le modèle
harmonisé disait que son gain ne se réduisait pas à la ponctuation : c'est vrai,
mais sans les `؟`, il n'est plus établi lui non plus. DODa-10K contient beaucoup
de `؟`, ce qui peut expliquer ce recul. **Ce n'est pas démontré.** *Précision du
même jour : pour les `؟` absents de l'entrée, les données ne vont pas dans ce
sens (entrée sur les « ? » tapés).*

**Contre le mélange 3, le modèle servi, les trois métriques progressent, avec et
sans les `؟`.** Évaluation, règles de sortie sur les deux modèles :

| | mélange 3 | sans DODa-10K | écart | écart sans les `؟` |
|---|---:|---:|---:|---:|
| CER | 0,1019 | 0,0919 | −0,0100 [−0,0159 ; −0,0041] | −0,0100 [−0,0159 ; −0,0041] |
| WER | 38,2 % | 34,2 % | −4,0 points [−5,5 ; −2,6] | −4,1 points [−5,6 ; −2,6] |
| SA | 32,4 % | 34,7 % | +2,2 points [+0,4 ; +4,0] | +2,1 points [+0,4 ; +3,8] |

**C'est la première fois depuis le mélange 3 que les trois écarts avec le modèle
servi sont établis, y compris sans les `؟`.** Parmi les questions probables, il
retire 5 `؟` au mélange 3 et en ajoute 1 (p = 0,22) : pas de perte significative,
mais un si petit nombre de cas ne prouve pas l'égalité. Sans règles de sortie, le
CER passe de 0,1033 à 0,0923, le WER de 38,9 à 34,6 % et la SA de 32,2 à 34,1 %.
Cette comparaison réunit plusieurs changements : `moul_sout`, 7 500 pas de plus et
le retrait de DODa-10K. Elle n'attribue donc le gain à aucun d'eux en particulier.
Elle n'était pas prévue par la règle.

**Entrées bruitées**, évaluation, sans règles de sortie, de `cbc759e` au modèle
sans DODa-10K. Aucun des 14 bruits ne se dégrade significativement. Trois
progressent avec p < 0,05 : les lettres allongées (114 phrases meilleures contre
76, p = 0,007), `kh` écrit `5` (23 contre 7, p = 0,005) et la ponctuation répétée
(100 contre 72, p = 0,039). Aucun ne résiste à une correction pour les 14 bruits
(seuil 0,0036). Avec les lettres allongées, les sorties plus de trois fois trop
longues passent de 10 à 6 : le défaut reste.

**Écriture phonétique.** Sur les phrases propres aussi, les sorties signalées
passent de 20 à 7 sur 440 : 13 quittent cette écriture, aucune n'y arrive
(p < 0,001). Il en reste 7 ou 8 selon l'entrée, contre 35 à 42 avec `cbc759e` sur
les quatre entrées modifiées. Le détecteur donne aussi de fausses alertes : ces
restes n'ont pas été examinés un par un.

**Limites.** Ce modèle n'a été entraîné qu'une fois. L'évaluation a déjà servi à
plusieurs comparaisons, et les valeurs de p ne corrigent pas ce réemploi. Le
résultat avec l'autre graine donnera une première idée de la variation entre
deux entraînements. Le garde-fou sur les `؟`, créé après avoir vu ce résultat,
**ne change pas le verdict de la règle fixée avant**. Contre `cbc759e`, sa
première condition n'est pas remplie. Ce recul devra donc être pris en compte
avant de choisir le modèle à servir.

**Copie des poids.** Branche `sans-doda10k` du dépôt privé, révision
`a1c213cc437d185fa8ca6d0b46256419cd44a984`, copiée depuis la version Kaggle
376392903. Configuration et tokenizer sont identiques à ceux de `cbc759e`. Les
poids ont la même taille, mais leur empreinte diffère de celle des autres modèles
du dépôt. Leurs sorties n'ont pas encore été comparées à `byt5_sans_doda10k.csv` :
c'est à faire avant de les utiliser. `README.md` et `calibration.json`, sur cette
branche, sont encore ceux du mélange 3.

### Règles suivantes, durcies avant de voir leurs résultats

Aucune prédiction de `temoin_g142` ou de `harmonise_g142` n'avait été lue à ce
moment. Le second entraînement bruité n'était pas lancé.

**Garde-fou sur les `؟`.** Il s'ajoute à la règle sur la graine et à celle du
second entraînement bruité, sans assouplir leurs conditions. Sur l'évaluation,
avec `python -m evaluation.questions` et les règles de sortie sur les deux
modèles :

- parmi les questions probables, les `؟` retirés ne dépassent pas
  significativement les `؟` ajoutés (p < 0,05) ;
- pour l'expérience sur la graine, dont la décision porte sur la SA, l'écart de
  SA sans les `؟` doit aussi être positif. Un gain de SA qui disparaît sans les
  `؟` ne sera pas présenté comme un gain établi.

Si l'une des conditions du garde-fou n'est pas remplie, l'issue est « non retenu »,
avec la raison. Pour la graine, le garde-fou s'applique à la comparaison au pas
7 500 et à la comparaison de contrôle, celle des modèles gardés automatiquement.

**Second entraînement bruité.** Son témoin est désormais le modèle sans DODa-10K,
et sa base `train_sans_doda10k.csv`. Le jeu « cinq » y ajoute 68 926 copies
(23,1 % du résultat) : 13 981 pour la consonne oubliée, 13 781 pour la lettre
voisine, 13 755 pour l'échange de lettres, 13 707 pour les voyelles omises et
13 702 pour les mots collés. Trois copies tombant sur le test sont écartées. Le
fichier compte 298 786 lignes. Les autres conditions ne changent pas. Les quatre
fautes de `neufs2` restent celles choisies avec `cbc759e`, avant tout résultat
d'un modèle bruité.

---

## 1er décembre 2026 — Les modèles se comparent à nombre de pas égal, précision écrite avant de voir les prédictions

**Constat.** Le témoin de la nouvelle paire, `temoin_g142`, est terminé. Ses pertes
de validation sont de 0,1174, 0,1148 puis 0,1150. La plus basse est au pas 5 000 :
**c'est ce checkpoint, et non le dernier, que l'entraînement a gardé.** C'est la
première fois. Les deux modèles de la première paire avaient gardé le dernier :

| entraînement | pertes aux pas 2 500, 5 000 et 7 500 | checkpoint gardé |
|---|---|---|
| `cbc759e` | 0,1186 ; 0,1159 ; 0,1148 | 7 500 |
| harmonisé | 0,1200 ; 0,1177 ; 0,1168 | 7 500 |
| `temoin_g142` | 0,1174 ; 0,1148 ; 0,1150 | **5 000** |

Comparé à un modèle harmonisé gardé au pas 7 500, ce témoin mélangerait deux
effets : l'harmonisation et le nombre de pas. Le dev garde aussi l'ancienne
écriture : sa perte ne pénalise pas les deux types de cibles de la même façon.
Elle ne doit donc pas fixer un nombre de pas différent pour chacun. Cet écart de
0,0002 est faible à côté de ceux entre deux graines : 0,0012 au pas 2 500 et
0,0011 au pas 5 000.

**Ce qui était connu au moment d'écrire cette précision.** La sortie de
l'entraînement de `temoin_g142`, pertes comprises. **Aucune prédiction de la
nouvelle paire n'avait été lue ni mesurée, et la sortie de `harmonise_g142`
n'avait pas été vue.**

**Précision de la règle sur la graine** (entrée suivante). Ses trois conditions ne
changent pas.

1. **Comparaison qui décide : les deux checkpoints du pas 7 500**, comme pour la
   première paire.
2. **Comparaison de contrôle : les deux modèles gardés automatiquement**, au plus
   bas de leur perte de validation. Si elle mène à une autre issue du tableau, le
   résultat est déclaré **non concluant**, et `cbc759e` reste le témoin. Cette
   précision ne peut donc pas rendre la règle plus facile à remplir.
3. Si le gain est confirmé, le choix entre les deux modèles harmonisés se fait sur
   la perte de validation du pas 7 500 des deux modèles.
4. Les écarts entre graines sont donnés au pas 7 500.

**Même principe pour les expériences suivantes, sans DODa-10K et second
entraînement bruité** : la comparaison qui décide se fait au pas 7 500, et celle
des modèles gardés sert de contrôle. Si le checkpoint gardé n'est pas le dernier,
la robustesse devra aussi être mesurée avec celui du pas 7 500. Aucun résultat de
ces deux expériences n'était connu.

**Outil.** `python -m evaluation.predire_test byt5-x/checkpoint-7500 sortie.csv
--pas 7500` relit un checkpoint et refuse un autre nombre de pas. Le décodage est
celui de l'entraînement. Avant de l'utiliser, on vérifie qu'il redonne le fichier
de prédictions d'un modèle gardé. L'entraînement garde au plus deux checkpoints :
le meilleur et le dernier, qui est donc toujours disponible.

---

## 30 novembre 2026 — Règle de l'expérience sur la graine, fixée avant tout entraînement

**Question.** Le gain de SA du modèle harmonisé, +1,5 point [+0,3 ; +2,8], se
reproduit-il avec une autre graine (entrée suivante) ? De combien deux
entraînements identiques diffèrent-ils ? Souleymane a validé cette expérience le
30 novembre.

**Entraînements.** Deux nouveaux, avec `GRAINE=142` au lieu de 42 :

| | fichier d'entraînement | première paire | nouvelle paire |
|---|---|---|---|
| témoin | `train_melange.csv` | `cbc759e` | `temoin_g142` |
| harmonisé | `train_harmonise.csv` | `harmonise` | `harmonise_g142` |

Les fichiers, le départ depuis le mélange 3, les 7 500 pas et les réglages restent
les mêmes. En reprise, le script ajoute 1 à la graine : 43 pour la première paire,
143 pour la nouvelle. La graine change l'ordre des exemples. Les 7 500 pas ne
couvrent que 480 000 des 960 000 lignes : elle change donc aussi **celles qui sont
vues**. Elle ne change ni le contenu du fichier, ni le tirage de NileChat. La
variation mesurée n'inclut donc pas ce tirage.

**Seule la nouvelle paire décide.** La première a fait naître l'hypothèse. La
réutiliser pour la confirmer favoriserait le gain. Les deux paires ne seront donc
pas regroupées pour décider.

**Règle**, sur l'évaluation, `harmonise_g142` contre `temoin_g142`, par
`apparier.py --harmoniser deux`. L'harmonisation des cibles est retenue si :

1. l'intervalle à 95 % de l'écart de **SA est entièrement au-dessus de 0** ;
2. aucun intervalle de CER ou de WER n'est entièrement du mauvais côté ;
3. au plus 2 sorties de `harmonise_g142` contiennent du latin.

Les issues possibles sont fixées d'avance :

| résultat | conclusion |
|---|---|
| les trois conditions sont remplies | **gain confirmé** : on harmonise les cibles des entraînements suivants |
| SA en hausse, mais l'intervalle contient 0 | **non concluant** : `cbc759e` reste le témoin |
| SA égale ou en baisse | **gain non reproduit** : `cbc759e` reste le témoin |
| SA confirmée, mais condition 2 ou 3 non remplie | non retenu, avec la raison |

Aucune troisième graine ne sera lancée pour obtenir un meilleur résultat, sauf
nouvelle décision et nouvelle règle.

**Choix entre les deux modèles harmonisés, si le gain est confirmé.** Celui dont
la perte finale sur le dev est la plus basse, sans regarder l'évaluation. Le dev
garde l'ancienne écriture, mais les deux modèles y sont traités de la même façon.

**Ce qui sera aussi donné, sans servir à décider** : l'écart entre les deux
témoins, puis entre les deux modèles harmonisés, en CER, WER et SA. Deux
entraînements par configuration donnent une première idée de cette variation, pas
une estimation fiable.

**Limites connues avant la mesure.**

- **Le test peut manquer un vrai gain.** Si le gain réel était exactement celui de
  la première paire, la condition 1 aurait environ 60 % de chances d'être
  remplie, au mieux. Ce calcul approché suppose 20 phrases de statut différent
  entre les deux modèles et ignore la variation de l'entraînement. Comme la
  première paire a été remarquée pour son résultat, le gain réel est
  probablement plus faible. Un résultat non concluant ne prouvera donc pas
  l'absence de gain.
- Les 678 phrases sont les mêmes que pour la première paire. Ce test montre si le
  gain tient à l'entraînement, pas s'il se retrouve sur d'autres phrases.
- Si l'expérience sans DODa-10K change la base, une harmonisation confirmée devra
  encore être mesurée sur cette nouvelle base.

**Modèle harmonisé de la première paire.** Ses poids sont dans la version Kaggle
376182344. Ils sont copiés depuis le 30 novembre sur la branche `harmonise` du
dépôt privé, révision `49e6f29446f1af4d40627690f194de1040948dda`. La copie est
complète, et l'empreinte des poids diffère de celles du mélange 3, de `cbc759e` et
du modèle bruité. Les sorties des poids copiés n'ont pas encore été comparées à
`byt5_harmonise.csv` : c'est à faire avant de les utiliser.

---

## 30 novembre 2026 — L'entraînement harmonisé gagne en exactitude, mais ne remplit pas sa règle

**Question.** Des cibles d'entraînement plus cohérentes font-elles mieux que les
deux règles appliquées en sortie ? La règle de décision était fixée avant la
mesure (entrée « Deux conventions harmonisées »).

**Entraînement.** Même protocole que le témoin `cbc759e`, seules les cibles
changent : 13 905 lignes pour « ف ال » et 3 327 pour la virgule, sur 960 000.
Départ des poids du mélange 3, 7 500 pas, 5 h 43. La perte de départ est de
0,1155, comme attendu. Les pertes de validation sont de 0,1200, 0,1177 puis
0,1168 : le dernier checkpoint est bien celui gardé.

**Mesure**, par `python -m evaluation.apparier byt5_harmonise.csv
byt5_moulsout_sans_latin.csv --harmoniser deux`. Les règles de sortie sont
appliquées aux deux modèles, en fp32 :

| | `cbc759e` | harmonisé | écart, intervalle à 95 % |
|---|---:|---:|---:|
| évaluation, 678 phrases : CER | 0,0938 | 0,0934 | −0,0004 [−0,0027 ; +0,0018] |
| évaluation : WER | 35,6 % | 34,8 % | −0,8 point [−1,6 ; +0,1] |
| évaluation : SA | 32,7 % | **34,2 %** | **+1,5 point [+0,3 ; +2,8]** |
| réglage, 172 phrases : CER | 0,0945 | 0,0920 | −0,0025 [−0,0102 ; +0,0034] |
| réglage : WER | 32,4 % | 31,2 % | −1,2 point [−2,9 ; +0,3] |
| réglage : SA | 32,0 % | 31,4 % | −0,6 point [−2,9 ; +1,7] |

| condition, sur l'évaluation | résultat | remplie |
|---|---|---|
| plus de phrases améliorées que dégradées, p < 0,05 | 61 contre 47, p = 0,21 | **non** |
| le WER baisse, la SA ne baisse pas | −0,8 point, +1,5 point | oui |
| au plus 2 phrases en latin | 0 | oui |

**Décision.** La première condition n'est pas remplie : **`cbc759e` reste le
témoin, avec les règles en sortie.** La règle n'est pas changée après coup, même
si le gain de SA la rend décevante.

**Ce que ce résultat apporte quand même.** Depuis le mélange 3, c'est le
premier modèle dont l'écart de SA avec son témoin a un intervalle positif : 15 phrases exactes gagnées, 5 perdues,
p = 0,041. Trois raisons empêchent d'en faire une preuve :

- le réglage ne le confirme pas : 2 phrases gagnées, 3 perdues. Il est petit, et
  son intervalle est compatible avec une hausse comme avec une baisse ;
- plusieurs modèles ont déjà été comparés sur ces phrases, sans correction pour
  les comparaisons multiples ;
- chaque modèle n'a été entraîné qu'une fois. Un écart de dix phrases peut venir
  de l'entraînement lui-même.

Ce gain ne se réduit pas à la ponctuation. Parmi les 15 phrases gagnées,
`cbc759e` n'avait qu'un écart de ponctuation dans 2 cas et d'espaces dans 2
autres. Sans ponctuation, la SA passe de 35,1 à 36,1 %.

*Précision du 1er décembre : sans les `؟`, cet écart de SA est de +1,0 point
[−0,1 ; +2,4]. Il n'est donc pas établi. Voir l'entrée de cette date.*

**Entrées bruitées**, évaluation, mêmes entrées, sans règles de sortie, de
`cbc759e` au modèle harmonisé. La première ligne donne l'écart propre sous les
mêmes conditions :

| entrée | CER | WER | SA | meilleures / pires | p | exactes gagnées / perdues |
|---|---:|---:|---:|---:|---:|---:|
| propre, 678 phrases | 0,0946 → 0,0934 | 36,0 → 34,8 % | 32,4 → 34,2 % | 72 / 52 | 0,088 | 17 / 5 |
| **lettres allongées**, 675 | 0,2113 → 0,1572 | 40,0 → 38,2 % | 25,0 → 27,1 % | 107 / 56 | < 0,001 | 18 / 4 |
| **emoji ajouté**, 678 | 0,1052 → 0,1046 | 36,9 → 35,8 % | 28,8 → 31,7 % | 87 / 59 | 0,025 | 24 / 4 |

Pour les douze autres bruits, aucun effet significatif sur les phrases, dans un
sens comme dans l'autre. Ces tests n'étaient pas prévus par la règle et ne
tiennent pas compte de leur nombre : celui des lettres allongées résisterait à
une correction sur 14 bruits, celui des emojis non.

**Lettres allongées : moins de boucles, mais pas seulement.** Les sorties plus de
trois fois trop longues passent de 10 à 5. Elles sont toutes inachevées et
portent une grande partie de l'écart de CER. Sans les 10 phrases concernées chez
l'un ou l'autre modèle, il reste un gain : 0,1264 → 0,1143. Le défaut n'est donc
pas corrigé.

**Écriture phonétique**, avec le détecteur de l'entrée sur DODa-10K. Avec une
majuscule initiale, 13 sorties la quittent et 1 y arrive (p = 0,002). Tout en
majuscules, 5 la quittent et 1 y arrive, ce qui n'est pas significatif
(p = 0,22). L'harmonisation ne retire donc pas ce défaut : il reste 30 sorties
signalées sur 394 avec une majuscule initiale, contre 42.

**Questions.** Sur les 7 `؟` justes que `cbc759e` ajoute sur le réglage, le
modèle harmonisé en perd un : `kirahowa ljow tmak`, « how is the weather there »
dans TerjamaBench, est bien une question.

**Phrases du réglage relues.** Les changements vont dans les deux sens. Le modèle
corrige حامدين, شي بلاصة et التيوري, mais remplace تلاتة par ثلاثة. Aucune règle
n'en est tirée.

**Ce que ça entraîne.**

- **L'expérience sans DODa-10K peut partir**, avec `HARMONISE = False` et
  `cbc759e` pour témoin. Souleymane a accepté de préparer cette expérience. La
  règle proposée dans l'entrée sur DODa-10K devient celle qui la juge.
- **Le modèle harmonisé n'est pas écarté.** Pour savoir si son gain de SA est
  réel, il faudrait réentraîner le témoin et le modèle harmonisé avec une autre
  graine, soit environ 11 h de GPU, et fixer la règle avant. Cela mesurerait
  aussi la variation d'un entraînement à l'autre, inconnue à ce jour. C'est une
  proposition, pas encore une décision.

---

## 30 novembre 2026 — moul_sout 36k n'apporte rien, et moul_sout est synthétique

**Accès et mesure.** L'accès à `atlasia/moul_sout_transliteration_36k` est ouvert.
Ses 35 923 lignes non vides ont été comparées au jeu de 71k, sans tenir compte de
la ponctuation, de la casse ni des variantes de lettres comme أ et ا :

| 36k face au 71k | part des lignes non vides |
|---|---:|
| même phrase arabe | 100 % |
| même arabizi | 100 % |
| même paire | 100 % |

Le 36k donne presque toujours un seul arabizi par phrase (0,6 % des phrases en
ont au moins deux), contre 90,9 % dans le 71k. Il garde du latin côté arabe dans
24,2 % des lignes, comme lui. Des 27 079 paires distinctes sans latin, 27 062 sont
déjà dans `train_v3`. Les 17 autres sont aussi dans le 71k, donc déjà passées par
les filtres de `ajouter_source.py`, sans être retenues.

**Décision.** Le 36k n'est ni extrait ni ajouté : il répéterait des exemples déjà
présents.

**Origine et droits.** Haitam03, membre public d'AtlasIA sur Hugging Face, a
répondu dans la [discussion](https://huggingface.co/datasets/atlasia/moul_sout_transliteration_36k/discussions/2) :

- les données sont **synthétiques** : un modèle Gemini a produit la
  translittération. La réponse ne dit pas quel côté il a produit, ni d'où vient
  l'autre. Les mots « vraies paires », dans l'entrée du 25 novembre, sont donc à
  corriger ;
- un **modèle** entraîné avec ces données peut être publié. La réponse invite à
  citer AtlasIA, à signaler les données générées par Gemini et à tenir compte des
  conditions applicables. Celles de Gemini n'ont pas été examinées. La fiche
  n'affiche toujours aucune licence, et la réponse ne dit rien de la publication
  des données.

**Ce que ça ne règle pas.** Cette autorisation ne vaut que pour moul_sout. Le
modèle apprend aussi avec NileChat, 42 % du mélange : CC-BY-ND-4.0 pour l'arabe,
CC-BY-NC-4.0 pour l'arabizi, lui aussi généré. Leur effet sur la publication d'un
modèle n'est pas tranché, pas plus que celui d'autres sources sans licence
affichée, comme `doda_synthetic`. **Le modèle et les données restent privés.**

**Ce que ça entraîne.** Le rapport devra dire que moul_sout et l'arabizi de
NileChat sont générés par des modèles. Les gains mesurés restent valables : le jeu
de test n'en fait pas partie, et les phrases qui le recoupent sont retirées avant
l'entraînement.

---

## 30 novembre 2026 — DODa-10K apprend au modèle une seconde façon d'écrire

**Point de départ.** Sur le réglage, 59 des 189 mots remplacés par `cbc759e`,
règles d'harmonisation appliquées, ne diffèrent de la référence que par des
voyelles longues, dans 50 phrases. Les phrases ont été relues avec l'arabizi et
la traduction anglaise, et en entier pour les cas ambigus. **Le classement
ci-dessous est une proposition, à valider par une personne qui parle darija :**

| classement proposé | mots | exemples, référence → sortie |
|---|---:|---|
| variante du même mot | 29 | غنمشي → غانمشي, إلا → إيلا, مشا → مشى |
| erreur probable | 10 | وشورط (short) → وشرط, نابغة → نبيغة, ملال → ملل |
| espace, article ou alignement | 7 | و حنا → وحنا, لواحد → الواحد |
| cas à trancher | 6 | حاس → حس, كتعواج → كتعوج |
| sortie plus proche de l'arabizi | 4 | `ntla9aw` : نتلاقو → نتلاقاو |
| écriture phonétique de toute la phrase | 3 | على → علا, فالمغرب → فلمغريب |

La moitié sont donc des variantes : aucune règle n'en est tirée. Les 3 derniers
ont mené à un problème plus large.

**Constat.** Certaines phrases passent entièrement à une écriture phonétique :
`t9der tsafr… flmghrib…` donne فلمغريب, والاكين, بلاسا, لمدينا et فناداري.

**Cause probable, la cible de DODa-10K.** `python -m evaluation.registre`, sur
`train_v3.csv` :

- **DODa-10K écrit en phonétique** : والاكين à 97 %, علا à 98 %, لخدما à 95 %. Ces
  trois formes sont à 0 % dans toutes les autres sources locales où le couple
  apparaît. NileChat, 42 % du mélange, n'a pas été examiné.
- **Les cibles se contredisent.** 8 211 de ses 9 444 lignes (86,9 %) ont le même
  arabizi qu'une ligne d'une autre source, et une autre cible à chaque fois. Pour
  `ch7al hadi f ssa3a`, le corpus donne شحال هادي ف الساعا et شحال هادي فالساعة؟.

Une autre hypothèse a été écartée : les majuscules à l'intérieur des mots, qui
notent les emphatiques. DODa-audio-V3 en a autant (22,9 % contre 22,6 %), avec
une écriture courante.

**Effet sur les sorties.** Un détecteur appris sur les suites de lettres des
cibles retrouve 66,4 % des lignes phonétiques non vues, pour 1 % de fausses
alertes. Sur les 440 phrases d'évaluation de trois mots et plus, il signale 20
sorties de `cbc759e` (4,5 %) et 16 références (3,6 %) : **sur le texte propre,
l'excès total est faible**. 15 sorties sont signalées sans que leur référence le
soit. Elles portent 75 des 1 519 erreurs de caractère de l'évaluation (4,9 %),
dont une partie peut avoir une autre cause.

**L'effet grandit avec des entrées courantes.** Mêmes phrases d'évaluation,
`cbc759e` en fp32, part des sorties signalées sans puis avec le bruit :

| bruit | phrases | sans → avec | basculent / reviennent | p |
|---|---:|---:|---:|---:|
| **majuscule initiale** | 394 | 4,3 → **10,7 %** | 26 / 1 | < 0,001 |
| tout en majuscules | 440 | 4,5 → 8,9 % | 19 / 0 | < 0,001 |
| emoji ajouté | 440 | 4,5 → 8,2 % | 17 / 1 | < 0,001 |
| ponctuation répétée | 440 | 4,5 → 8,0 % | 18 / 3 | 0,002 |

Le réglage, 110 phrases, ne montre d'effet significatif pour aucun d'eux. Le
détecteur se trompe aussi : il signale par exemple لايسمح, qui n'est pas une
transcription phonétique. La mesure de robustesse n'avait trouvé aucun effet
significatif de la majuscule initiale sur les erreurs de caractère. Le lien avec
DODa-10K reste à prouver.

**Correction automatique écartée.** DODa-audio donne la version phonétique et la
version courante d'une phrase. 8 240 lignes de DODa-10K y ont le même arabizi et
la même version phonétique. Mais la version courante a perdu 1 343 des 1 511 `؟`
finaux. Pour 292 lignes, ses consonnes diffèrent de plus de 30 %, et certaines
changent de sens : `achnahoa ATM?` devient « où y a-t-il un distributeur ? ».

**Expérience proposée, à décider.** Le même entraînement que le témoin, sans
DODa-10K, seule variable changée. Les données restent dans le corpus : seule
l'expérience dira s'il faut les écarter. Les poids de départ, ceux du mélange 3,
ont déjà appris cette source, ce qui peut réduire l'effet mesuré. Elle doit
précéder le second entraînement bruité, dont les copies reprennent aussi
DODa-10K.

**Règle proposée, avant toute mesure**, sur l'évaluation, contre le témoin et
avec les mêmes règles en sortie. Le modèle est retenu s'il remplit les quatre
conditions :

1. **test propre** : ni les phrases ni les phrases exactes ne se dégradent
   significativement, et aucun intervalle à 95 % du CER, du WER ou de la SA n'est
   entièrement du mauvais côté ;
2. au plus 2 phrases restent en latin ;
3. **registre** : avec la majuscule initiale comme tout en majuscules, plus de
   sorties quittent l'écriture phonétique qu'il n'en arrive (p < 0,05). Le
   détecteur et son seuil restent ceux appris ici ;
4. **questions** : parmi les 7 du réglage auxquelles `cbc759e` ajoute un `؟` juste,
   au plus une le perd. DODa-10K en montre beaucoup au modèle, et la version
   courante de DODa-audio les retire souvent.

---

## 30 novembre 2026 — L'exactitude de phrase stagne depuis le mélange 3

**Ce qui manquait.** Le test du signe ne dit rien de la taille d'un écart, ni du
WER. `evaluation/apparier.py` ajoute un bootstrap apparié : 10 000 tirages de
phrases, les mêmes pour les deux modèles, et l'intervalle à 95 % de chaque écart.
Il suppose les phrases indépendantes, ce que les quasi-doublons du test ne
respectent pas tout à fait. Il ne mesure pas la variation d'un entraînement à
l'autre, qui reste inconnue.

| évaluation, 678 phrases | écart de CER | écart de WER, points | écart de SA, points |
|---|---:|---:|---:|
| mélange 3 − baseline | −0,0666 [−0,0757 ; −0,0577] | −11,5 [−13,9 ; −9,1] | +14,6 [+11,2 ; +18,1] |
| prolongé − mélange 3 | −0,0029 [−0,0074 ; +0,0010] | −0,5 [−1,6 ; +0,5] | −0,6 [−1,9 ; +0,7] |
| `cbc759e` − prolongé | −0,0058 [−0,0102 ; −0,0017] | −2,3 [−3,9 ; −0,9] | +0,9 [−0,7 ; +2,7] |
| `cbc759e` − mélange 3 | −0,0087 [−0,0138 ; −0,0040] | −2,9 [−4,3 ; −1,5] | +0,3 [−1,5 ; +2,1] |
| bruité − `cbc759e` | +0,0017 [−0,0014 ; +0,0051] | +0,4 [−0,6 ; +1,5] | +0,6 [−1,0 ; +2,4] |

**Lecture.** Sur ces phrases, `cbc759e` améliore le CER et le WER du mélange 3 et
de son témoin : les intervalles ne contiennent pas 0. **Aucune amélioration de la
SA n'est établie depuis le mélange 3**, alors que le cadrage l'impose.

**Pourquoi la SA stagne.** Une phrase fausse l'est souvent de peu. Avec
`cbc759e`, 110 des 458 phrases fausses de l'évaluation sont à un caractère de
l'exactitude, et 121 à deux : la moitié en tout. Sur le réglage, beaucoup
d'écarts d'un caractère sont des variantes d'écriture, comme غنسخف et غانسخف. La
SA chute aussi avec la longueur : 71 % pour un mot, 2 % à partir de neuf.

**Une règle essayée, puis retirée : enlever le `؟` ajouté.** Le modèle ajoute
parfois un `؟` final que l'entrée n'a pas. Sur le réglage, avec `cbc759e`, aucune
des 7 références concernées ne le porte. J'en avais conclu qu'il était faux, et
proposé de le retirer. **C'était une erreur, relevée par Souleymane** : les 7
phrases sont de vraies questions, comme `wach kliti chi haja ola walo` ou
`chal 3omrak`. Leur `؟` est correct, et PO-01 présente ce comportement comme une
réussite. La référence, elle, n'est pas constante : pour `w9tach bghiti
ntla9aw`, elle ajoute le `؟` que l'arabizi n'a pas.

Cette règle aurait fait passer la SA d'évaluation de 32,7 à 34,1 %, et le WER de
35,6 à 34,9 %, règles d'harmonisation déjà appliquées, en retirant un signe juste
des sorties vérifiées : un meilleur score pour un moins bon résultat. Elle est
donc retirée du code (elle figurait au commit `62f4a6b`), et **ces chiffres ne
sont pas des résultats du modèle**. Ils montrent seulement combien peut coûter un
signe absent de la référence. Les 7 phrases du réglage ont été vérifiées, pas
celles de l'évaluation.

Les deux règles de `harmoniser.py` sont d'un autre ordre : elles choisissent une
écriture parmi plusieurs, sans retirer de signe. La virgule arabe suit PO-03, et
فالدار remplace ف الدار.

**Ce que ça entraîne.**

- Une règle ne se juge plus seulement à son score : les phrases du réglage
  qu'elle modifie sont lues, pour vérifier qu'elle n'enlève rien de juste.
- La mesure sans ponctuation, dans `evaluation/conventions.py`, reste la mesure
  secondaire qui ne pénalise pas ce signe. La mesure stricte reste la principale.
- Toute nouvelle comparaison donne CER, WER et SA avec leur intervalle.

---

## 30 novembre 2026 — Règle du second entraînement bruité, fixée avant toute mesure

**Question.** Le premier entraînement bruité ne généralise pas à trois fautes
neuves (entrée suivante). Apprendre des fautes plus variées y suffit-il ?

**Expérience préparée.** `bruiter_entrainement.py` reçoit un jeu « cinq » :
l'échange de deux lettres, les voyelles omises et les mots collés, plus la
consonne oubliée et la lettre voisine. La quantité totale de bruit ne change pas,
30 % de copies, soit 71 757 au lieu de 71 755, et environ 14 000 par faute au
lieu de 24 000. Le jeu « trois » rend encore le même fichier, octet pour octet.
Le départ, les 7 500 pas et les réglages sont ceux du témoin : le modèle
harmonisé s'il est retenu, sinon `cbc759e`. La base et l'harmonisation des cibles
sont aussi celles du témoin.

**Test.** `robustesse_modele.py --jeu neufs2`, quatre fautes absentes des deux
jeux d'entraînement :

- une touche voisine frappée en plus ;
- une espace qui coupe un mot ;
- une voyelle prise pour une proche (a/e, e/i, o/u) ;
- une lettre voisine sur un clavier QWERTY, mais pas sur AZERTY. Le modèle apprend
  les voisines AZERTY : cette faute dit s'il sait corriger une lettre remplacée
  ou s'il a retenu des paires. Aucune des deux dispositions n'a été vérifiée
  auprès de vrais utilisateurs.

**Choix des fautes du test, avant tout entraînement.** Une faute qui ne gêne pas
le témoin ne peut pas montrer de progrès, comme la lettre doublée. Une faute
n'est donc gardée que si elle dégrade significativement `cbc759e` sur les 172
phrases de réglage : plus de phrases pires que meilleures que sans faute, avec
p < 0,05. Aucun résultat d'un modèle bruité n'entre dans ce choix. Il faut en
garder au moins trois, sinon le test est à revoir avant l'entraînement.

**Règle de décision**, sur l'évaluation, contre le témoin. Les deux modèles
reçoivent les mêmes règles de sortie. CER, WER et SA sont donnés partout. Le
modèle remplace le témoin s'il remplit les trois conditions :

1. **test propre** : ni les phrases ni les phrases exactes ne se dégradent
   significativement, et au plus 2 phrases restent en latin ;
2. **fautes apprises** : au moins quatre sur cinq progressent avec p < 0,05 ;
3. **généralisation** : parmi les fautes gardées, au moins la moitié, et jamais
   moins de deux, progressent avec p < 0,05. Aucune des quatre ne se dégrade
   significativement.

S'il ne remplit que les deux premières, il reste candidat pour les fautes
apprises, sans pouvoir être présenté comme plus robuste en général. Le comparer
au premier modèle bruité dira si la variété aide, mais seulement si les deux ont
la même base et les mêmes cibles.

Cette règle ne corrige pas les comparaisons multiples, et l'évaluation a déjà
servi plusieurs fois : ses valeurs de p restent optimistes.

**Choix des fautes : les quatre sont gardées.** Mesure faite ensuite, avec
`cbc759e` seul, en fp32 et sans règles de sortie, sur les 172 phrases de réglage :

| faute, phrases | CER, propre → bruité | WER | SA | pires / meilleures | p |
|---|---:|---:|---:|---:|---:|
| lettre ajoutée, 171 | 0,0963 → 0,1505 | 33,2 → 47,0 % | 31,6 → 5,8 % | 125 / 7 | < 0,001 |
| mot coupé, 171 | 0,0963 → 0,1669 | 33,2 → 60,6 % | 31,6 → 2,9 % | 140 / 9 | < 0,001 |
| voyelle changée, 171 | 0,0963 → 0,1147 | 33,2 → 39,4 % | 31,6 → 18,1 % | 67 / 6 | < 0,001 |
| voisine QWERTY, 169 | 0,0960 → 0,1556 | 33,2 → 50,0 % | 31,4 → 1,2 % | 140 / 5 | < 0,001 |

Il en fallait au moins trois. Le test est donc valable, et la condition 3 demande
au moins **deux progrès significatifs sur quatre**, sans dégradation
significative. Une seule faute fabriquée suffit à faire perdre presque toutes les
phrases exactes, sauf la voyelle changée. Cela ne dit rien de sa fréquence dans de
vrais messages.

**Témoin.** L'entraînement harmonisé n'est pas retenu. L'expérience sans DODa-10K
passe avant celle-ci : elle fixe la base, donc le témoin.

---

## 30 novembre 2026 — L'entraînement bruité ne généralise pas aux fautes neuves

**Question.** Le modèle bruité corrige les trois fautes qu'il a apprises. Tient-il
mieux des fautes qu'il n'a jamais vues ?

**Mesure.** `robustesse_modele.py --jeu neufs`, en fp32, sur l'évaluation, contre
le témoin `cbc759e`. Poids du modèle bruité : `5506f2e`, branche `bruit`.

| évaluation, témoin → bruité | CER | WER | SA | meilleures / pires | p | exactes gagnées / perdues |
|---|---:|---:|---:|---:|---:|---:|
| consonne oubliée, 670 phrases | 0,1454 → 0,1468 | 49,1 → 49,1 % | 4,6 → 4,8 % | 70 / 87 | 0,20 | 4 / 3 |
| lettre doublée, 670 | 0,1016 → 0,1038 | 36,8 → 37,5 % | 28,1 → 27,2 % | 68 / 81 | 0,33 | 13 / 19 |
| lettre voisine, 670 | 0,1468 → 0,1470 | 49,1 → 49,4 % | 3,3 → 3,9 % | 93 / 97 | 0,83 | 9 / 5 |

Le WER et la SA viennent d'une seconde passe, faite avec la version du script qui
les affiche. Elle retrouve les mêmes CER, les mêmes nombres de phrases et les
mêmes p que la première. Aucun WER ne baisse. Le réglage montre la même absence
de gain.

**Lecture.** Aucun des trois bruits ne progresse, et aucun ne se dégrade
significativement. La règle fixée avant la mesure en demandait deux avec
p < 0,05. Le gain sur les bruits appris ne s'étend donc pas, de façon
détectable, à ces trois fautes.

Elles ne sont pas toutes aussi graves. Chez le témoin, une lettre doublée laisse
le CER à 0,102. Une consonne oubliée ou une lettre voisine le portent à environ
0,146, presque autant qu'un échange de lettres. Le CER propre, sur les 678
phrases, est de 0,0946.

**Décision.** `cbc759e` reste le modèle à servir, et l'entraînement harmonisé part
de sa base, sans bruit. Le modèle bruité reste sur sa branche. Ses gains sur les
mots collés, les échanges de lettres et les voyelles omises restent valables,
mais ils ne valent que pour ces bruits.

**Ce que ça entraîne.** Un prochain entraînement bruité devra couvrir plus de
types de fautes. Des types de fautes devront rester hors de l'entraînement pour
le test, et de nouveaux remplacer ceux qui y entrent. Ces bruits restent
fabriqués : leur part dans les vrais messages n'est pas mesurée.

---

## 30 novembre 2026 — Deux conventions harmonisées : un petit gain, sans réentraînement

**Question.** La virgule arabe et la forme collée de ف ال (entrée suivante)
améliorent-elles le modèle ? Faut-il réentraîner pour les obtenir ?

**Confirmation sur le réglage, 172 phrases.** Devant ال, les références collent
ف 11 fois sur 11. `cbc759e` le colle 4 fois et l'isole 3 fois. Les autres
clitiques sont déjà presque toujours collés devant ال : la règle se limite à ف ال.

**Règles.** `donnees/harmoniser.py` colle ف ال et convertit la virgule latine,
sauf entre deux chiffres ou contre une lettre latine (PO-02). في ال n'est pas
touché. Elles s'appliquent aux sorties d'un modèle ou aux cibles d'un fichier
d'entraînement, jamais aux références : `normaliser_cible` ne change pas, et le
script refuse un fichier qui contient des phrases du test.

**Mesure, règles appliquées aux seules sorties**, par
`python -m evaluation.apparier f.csv f.csv --harmoniser apres` :

| | CER | WER | SA | meilleures / pires | p |
|---|---:|---:|---:|---:|---:|
| `cbc759e`, réglage | 0,0967 → 0,0945 | 33,3 → 32,4 % | 31,4 → 32,0 % | 6 / 0 | 0,03 |
| `cbc759e`, évaluation | 0,0946 → 0,0938 | 36,0 → 35,6 % | 32,4 → 32,7 % | 17 / 6 | 0,035 |
| modèle bruité, réglage | 0,0975 → 0,0950 | 34,4 → 33,5 % | 29,7 → 30,2 % | 7 / 0 | 0,02 |
| modèle bruité, évaluation | 0,0964 → 0,0949 | 36,5 → 35,8 % | 33,0 → 33,5 % | 21 / 6 | 0,006 |

Aucune phrase exacte n'est perdue.

**Lecture.** Les trois métriques progressent, mais de peu : 0,4 à 0,7 point de
WER sur l'évaluation. C'est bien moins que les 3,6 points des clitiques dans
l'entrée suivante. Ce plafond neutralisait les deux côtés et d'autres formes. Sur
le réglage, le reste se disperse, et les références hésitent elles-mêmes, comme
entre و collé et و isolé. Les valeurs de p de l'évaluation sont optimistes : ses
références avaient été regardées avant de choisir les règles.

**Expérience préparée.** Un entraînement harmonisé peut faire mieux que ces
règles si des cibles plus cohérentes profitent au reste. Il se fait sur le
mélange final, NileChat compris, car NileChat en fournit 42 %. Le dev garde
l'ancienne écriture, pour que la perte de départ reste comparable. Les pertes
suivantes ne se comparent pas exactement à celles du témoin, et il faut vérifier
que le checkpoint gardé est le dernier. Tout le reste suit le témoin : `cbc759e`,
ou le modèle bruité s'il généralise aux fautes neuves.

**Règle fixée avant la mesure**, sur l'évaluation, contre le témoin **avec les
règles appliquées aux sorties des deux modèles** (`--harmoniser deux`).
L'entraînement harmonisé est retenu si :

- plus de phrases s'améliorent qu'il ne s'en dégrade, avec p < 0,05 ;
- le WER baisse, et la SA ne baisse pas ;
- au plus 2 phrases restent en latin.

Sinon, on garde le témoin, avec les règles en sortie. Les activer dans le service
est une décision séparée : elles restent pour l'instant un outil de mesure.

---

## 30 novembre 2026 — Les conventions d'écriture expliquent environ un quart du WER

**Question.** Le meilleur modèle a un WER de 36,0 %. Vient-il de vraies erreurs,
ou de conventions d'écriture et de normalisation que nous n'avons pas tranchées ?

**Mesure.** `python -m evaluation.conventions`, sur les 678 phrases
d'évaluation. Chaque règle s'applique aux références comme aux prédictions, en
cumul. Les trois métriques sont données à chaque pas ; SA est l'exactitude de
phrase.

| `cbc759e` | CER | WER | SA |
|---|---:|---:|---:|
| **strict, mesure principale** | 0,0946 | **36,0 %** | 32,4 % |
| + ponctuation ignorée | 0,0902 | 34,0 % | 34,7 % |
| + hamzas | 0,0853 | 32,5 % | 37,2 % |
| + ة, ه et ا confondus en fin de mot | 0,0831 | 32,1 % | 37,8 % |
| + vélaires, ڤ/ف, پ/ب | 0,0822 | 31,7 % | 38,2 % |
| + clitiques : في الدار = ف الدار = فالدار | 0,0769 | 28,1 % | 40,4 % |
| + اللي / لي | 0,0765 | 27,7 % | 40,7 % |
| + كاي / كي | 0,0757 | **27,3 %** | 41,0 % |
| borne : sans voyelles longues ni hamzas | 0,0516 | 17,9 % | 56,6 % |

La baseline passe de 50,4 % à 40,8 %, et l'écart avec elle à peine, de 14,4 à
13,5 points : ces règles ne changent pas la conclusion du projet.

**Lecture.** Ensemble, ces règles retirent 8,7 points, soit 24 % du WER : 3,6
pour les clitiques, 2,0 pour la ponctuation et 1,5 pour les hamzas. Elles sont
permissives, et certaines confondent des mots distincts : c'est un plafond. La
borne retire encore 9,4 points, qui mêlent variantes d'écriture et vraies
erreurs de voyelles, sans qu'on puisse les séparer ici. Le reste, 17,9 %,
résiste à toutes ces règles.

**Ce que les références et les sources montrent** (hors *incorrect_spellings*
pour les références et les sorties) :

| | références | `cbc759e` | DODa-10K | `doda_synthetic` | daa-pairs |
|---|---:|---:|---:|---:|---:|
| ف ال en deux mots, parmi فال, ف ال et في ال | 1,8 % | **40,4 %** | 87,6 % | 54,3 % | 11,6 % |
| virgule latine | 0 % | **12,7 %** | 96,5 % | 0,2 % | 0,4 % |
| كاي/كات, face à كي/كت | 22,0 % | 28,3 % | 86,2 % | 46,8 % | 5,6 % |
| اللي, face à لي | 57,9 % | 72,3 % | 44,9 % | 85,6 % | 88,1 % |

- **Les sources d'entraînement se contredisent.** Pour ف ال et la virgule, le
  modèle s'écarte nettement des références.
- **Les références se contredisent aussi.** Pour `li` en entrée, elles donnent
  25 fois اللي et 18 fois لي. L'entrée seule ne dit pas laquelle choisir : une
  règle unique ne donnera jamais toujours la bonne forme.
- **La virgule est un écart à PO-03.** Le cahier demande la ponctuation arabe,
  mais `normaliser_cible` ne convertit que `?` et `;`. La convertir des deux
  côtés ne change le WER que de 0,1 point.

**Des références volontairement fautives.** Dans *incorrect_spellings*, la
référence arabe porte souvent des fautes : البوم pour اليوم, سكرا pour شكرا,
غانمسي pour غانمشي. Sur 50 phrases, 48 ont la même traduction anglaise qu'une
phrase d'un autre thème, ce qui permet de les comparer. Un modèle qui écrit juste
y est parfois compté faux. Sans ce thème, sur 638 phrases, `cbc759e` a un CER de
0,0924, un WER de 35,2 % et une SA de 33,9 %. Le jeu de test reste figé : ce
chiffre est secondaire.

**Décision.**

- La mesure stricte sur les 678 phrases reste la principale. Choisir une règle
  parce qu'elle améliore le score reviendrait à ajuster la mesure au résultat.
- **Toutes les mesures donnent désormais CER, WER et SA** : `apparier.py`,
  `quantification.py` et `robustesse_modele.py` ne les donnaient pas tous.
- Deux conventions sont candidates à l'harmonisation des **cibles
  d'entraînement**, sans toucher au test : la virgule arabe, que PO-03 demande
  déjà, et la forme collée de ف ال. Pour cette dernière, les références
  d'évaluation ont été regardées ici : le choix doit être confirmé sur les 172
  phrases de réglage, et son gain sur l'évaluation sera optimiste. PO-01
  prévoit de ramener les cibles à la convention de TerjamaBench, mais PO-02 ne
  retouche pas le français : ces règles ne le toucheront pas.

**À arbitrer.** PO-03 laisse les emojis à leur place et ne réduit pas les
allongements, sans aucun prétraitement de l'entrée. Les règles `emojis`, qui les
déplace à la fin, et `repetitions` s'en écartent. Elles restent inactives ; les
activer demandera une décision explicite, avec leur mesure.

**Comparer avec un autre WER.** Un WER dépend du jeu, des références et de la
normalisation. Celui d'un système TTS compare souvent un texte à ce qu'un
modèle de reconnaissance vocale entend dans l'audio produit : ce serait une
autre tâche. Il ne se compare au nôtre qu'avec les mêmes phrases, les mêmes
références et la même normalisation.

---

## 30 novembre 2026 — Le CER sur 172 phrases ne suffit pas à choisir les couches int8

**Mesure.** Réglage, int8 décodé une phrase à la fois, prédictions gardées pour
comparer phrase par phrase au fp32.

| | CER | WER | SA | meilleures / pires | p |
|---|---:|---:|---:|---:|---:|
| `cbc759e`, fp32 | 0,0967 | 33,3 % | 31,4 % | | |
| `cbc759e`, 116 couches | 0,0937 | 34,4 % | 32,0 % | 8 / 12 | 0,50 |
| `cbc759e`, 129 couches | 0,0882 | 32,0 % | 33,1 % | 26 / 23 | 0,78 |
| mélange 3, fp32 | 0,1179 | 36,7 % | 29,7 % | | |
| mélange 3, 116 couches | 0,1348 | 37,3 % | 30,2 % | 7 / 9 | 0,80 |
| mélange 3, 117 couches, avec la tête | 0,1159 | 37,5 % | 30,2 % | 26 / 26 | 1,00 |
| mélange 3, 129 couches | 0,1378 | 38,6 % | 31,4 % | 28 / 21 | 0,39 |
| mélange 3, sortie des feed-forward de l'encodeur seule | 0,1366 | 36,3 % | 30,8 % | 9 / 4 | 0,27 |

**Lecture.** Sur le mélange 3, la dégradation apparente vient surtout de la
phrase 0832, coupée à 60 caractères dans trois configurations. Sans elle ni la
0825, la sortie des feed-forward de l'encodeur donne 0,1089, contre 0,1072 en
fp32. Le gain de `cbc759e` avec 129 couches, 34 erreurs de moins, tient lui
aussi à peu de phrases : les deux plus gros écarts en valent 20 et 19. Aucun
test du signe n'est significatif, ce qui ne prouve pas l'équivalence.

La tête, qui doublait le CER le 20 novembre, ne dégrade pas le mélange 3 en
décodage une phrase à la fois (117 couches). Le décodage par lots est la cause
probable, mais elle n'a pas été isolée.

**Sur l'évaluation**, `cbc759e` donne en fp32 un CER de 0,0946 et une SA de
32,4 %. Il donne 0,0955 et 32,6 % avec 116 couches, 0,0943 et 34,2 % avec 129.
Deux configurations y ont été mesurées, au lieu de la seule prévue : 116 par
erreur, puis 129, que la règle de sélection avait retenue. Le WER n'y a pas été
relevé. Les latences, issues de passes différentes, ne se comparent pas.

**Décision.** La tolérance de 2 % sur le CER du réglage ne suffit pas à choisir
une configuration. Le choix entre 116 et 129 couches reste ouvert. Il se fera
sur le modèle à servir, avec les trois métriques, le test du signe et le nombre
de phrases coupées.

---

## 29 novembre 2026 — L'entraînement bruité corrige les fautes apprises ; reste à savoir s'il généralise

**Question.** Aucune règle ne corrige les fautes de frappe, les voyelles omises
ni les mots collés. Le modèle peut-il apprendre à les tenir ?

**Expérience.** La reprise du modèle `moul_sout` sans latin (`cbc759e`, le
témoin), à une variable près : `donnees/bruiter_entrainement.py` ajoute à la
base 71 755 copies bruitées, 30 % de ses lignes, à cible inchangée. Environ
24 000 copies par bruit. Même départ, 7 500 pas. Perte de validation finale :
0,1142, contre 0,1148. Les deux modèles sont mesurés en fp32 sur les mêmes
entrées.

**Règle fixée avant la mesure**, sur l'évaluation, contre le témoin. Sur le test
propre : pas de dégradation significative des phrases ni des phrases exactes, et
au plus 2 phrases en latin. Sur le test bruité : p < 0,05 pour au moins deux des
trois bruits appris, et aucun autre bruit significativement dégradé.

| évaluation, témoin → bruité | CER | WER | SA | meilleures / pires | p |
|---|---:|---:|---:|---:|---:|
| propre, 678 phrases | 0,0946 → 0,0964 | 36,0 → 36,5 % | 32,4 → 33,0 % | 61 / 61 | 1,00 |
| mots collés, 522 | 0,1270 → 0,1087 | 46,9 → 39,9 % | 12,5 → 18,0 % | 193 / 51 | < 0,001 |
| faute de frappe, 670 | 0,1474 → 0,1414 | 46,0 → 45,2 % | 7,9 → 12,4 % | 152 / 74 | < 0,001 |
| voyelles omises, 659 | 0,1250 → 0,1204 | 43,1 → 41,7 % | 16,1 → 19,7 % | 129 / 72 | < 0,001 |
| emoji, 678 | 0,1052 → 0,1113 | 36,9 → 37,3 % | 28,8 → 29,5 % | 76 / 100 | 0,08 |
| lettres allongées, 675 | 0,2113 → 0,1914 | 40,0 → 40,6 % | 25,0 → 26,7 % | 106 / 105 | 1,00 |

Aucune phrase propre d'évaluation ne garde de latin. Les autres bruits ne
changent pas significativement.

**Lecture.** La règle est remplie. La perte due au bruit, mesurée sur les phrases
que chacun modifie, se réduit de 62 % pour les mots collés, de 21 % pour les
voyelles omises et de 15 % pour les fautes de frappe : ces deux derniers restent
des faiblesses. Quatre réserves :

- **le test emploie les générateurs de bruit de l'entraînement**. Il ne dit rien
  des autres fautes ;
- **aucune mesure ne porte encore sur de vraies fautes.** Corrigé le
  30 novembre : cette entrée prenait *incorrect_spellings*, 2 phrases meilleures
  et 9 pires (p = 0,065), pour un test de vraies fautes. Or ses références
  portent elles aussi des fautes volontaires, et un modèle qui écrit juste peut
  y être compté faux. Sur les 48 phrases appariées à une version d'un autre
  thème, réglage compris, et contre la référence de cette version, le modèle
  bruité reste sans gain visible : 4 meilleures, 10 pires, p = 0,18 ;
- **l'allongement ne s'améliore pas.** Son CER tient surtout aux sorties qui
  s'emballent, 10 pour le témoin et 7 pour le modèle bruité. Sans elles, il passe
  de 0,126 à 0,131 ;
- **l'évaluation a déjà servi à plusieurs décisions successives.** Ses valeurs
  de p sont donc optimistes.

**Décision.** Le modèle bruité est candidat, mais il ne remplace pas encore
`cbc759e`. `robustesse_modele.py --jeu neufs` ajoute trois fautes absentes de
l'entraînement : une consonne oubliée, une lettre doublée, une lettre remplacée
par sa voisine de clavier AZERTY. Cette disposition est une hypothèse.

**Règle fixée avant cette mesure**, sur l'évaluation, contre le témoin : le
modèle bruité généralise si au moins deux des trois bruits neufs progressent avec
p < 0,05 et qu'aucun ne se dégrade significativement. Sinon, `cbc759e` reste le
modèle à servir.

---

## 26 novembre 2026 — En int8, la sortie d'une phrase dépendait de son lot

**Constat.** Sur 64 phrases du réglage, avec le mélange 3, 11 donnent en int8 une
autre sortie selon qu'elles sont décodées en lot ou seules. En fp32, aucune. Une
même phrase pouvait donc recevoir deux réponses de `/normaliser` et de
`/normaliser/lot`.

**Explication probable.** La quantification dynamique calcule l'échelle des
activations sur tout le tenseur, donc sur toutes les phrases du lot et leur
remplissage. Les deux causes n'ont pas été séparées.

**Décision.** En int8, `Normaliseur` décode une phrase à la fois ; le fp32 garde
ses lots. Un lot int8 passe de 0,47 à 1,31 s par phrase sur cette mesure, et une
requête seule ne change pas. `evaluation/quantification.py` décode de même.

**Ce que ça entraîne.** Les chiffres int8 du 20 et du 26 novembre obtenus par
lots portent ce bruit, calibration comprise : elle est à refaire avant de servir
cette version. La mesure de robustesse du 26 novembre a été refaite sans lots
sur le réglage, et les quatre bruits les plus nocifs sont les mêmes. Elle ne l'a
pas été sur l'évaluation : le tableau de l'entrée sur la robustesse reste celui
obtenu par lots.

---

## 26 novembre 2026 — Sans son latin, `moul_sout` donne le meilleur modèle mesuré

**Question.** Les 17 212 lignes de `moul_sout` qui portent du latin côté arabe
apprennent au modèle à recopier le français (entrée suivante). Sans elles, que
vaut le reste de la source ?

**Expérience.** La même reprise, à une variable près : `extract_moul_sout.py`
écarte désormais ces lignes. `ajouter_source.py` ajoute 52 443 lignes, dont
52 086 de `moul_sout`, et `train_v3.csv` compte 239 304 lignes. Depuis les
poids du mélange 3 : 7 500 pas, mêmes réglages, 5 h 19 d'entraînement.

**Règle fixée avant la mesure.** Contre le témoin prolongé, sur l'évaluation, le
modèle devient candidat s'il garde au plus 2 phrases en latin, ne perd pas
significativement de phrases exactes, et améliore plus de phrases qu'il n'en
dégrade. Il ne remplace le modèle servi que si le test du signe contre le
mélange 3 donne p < 0,05.

| | mélange 3 | prolongé | `moul_sout` avec latin | **sans latin** |
|---|---:|---:|---:|---:|
| perte de validation | 0,1155 | 0,1136 | 0,1150 | 0,1148 |
| réglage, 172 phrases : CER | 0,1179 | 0,1119 | 0,1136 | **0,0967** |
| réglage : phrases exactes | 51 | 51 | 56 | 54 |
| évaluation, 678 phrases : CER | 0,1033 | 0,1004 | 0,1153 | **0,0946** |
| évaluation : WER | 0,3891 | 0,3839 | 0,3728 | 0,3604 |
| évaluation : phrases exactes | 218 | 214 | 223 | 220 |
| évaluation : phrases avec latin | 1 | 1 | 25 | **0** |

| test apparié, évaluation | phrases meilleures / pires | p | exactes gagnées / perdues | p |
|---|---:|---:|---:|---:|
| contre le témoin | 93 / 68 | 0,058 | 20 / 14 | 0,39 |
| contre le mélange 3 | 102 / 70 | **0,018** | 20 / 18 | 0,87 |

**Lecture.** Le latin a disparu : aucune phrase d'évaluation n'en garde, contre
une pour tous les autres modèles. Contre le témoin, le CER baisse de 5,8 % sur
l'évaluation et de 13,6 % sur le réglage. Le gain est réparti, mais d'abord
sur les voyelles longues (−62 opérations) et les espaces (−34). Les espaces en
trop passent de 179 à 129, avec 15 espaces manquants de plus : l'effet propre à
`moul_sout`, déjà vu avec son latin, survit sans lui. Les phrases longues en
profitent le plus : 0,085 à 0,070, 19 phrases meilleures contre 9.

Rien ne se dégrade significativement. Les écarts défavorables sont petits et
sur peu de phrases : Tétouan, 3 phrases meilleures contre 5 ; *common_phrases*,
5 contre 11.

**Décision.** Les trois conditions de candidature sont remplies, et le test
contre le mélange 3 donne p = 0,018. Ce modèle remplace le mélange 3. Avant
d'être servi, il doit être publié sur une révision du dépôt du modèle, privé,
puis :

- calibré, avec le décodage int8 d'une phrase à la fois ;
- revérifié pour la quantification : les couches retenues l'ont été pour le
  mélange 3 ;
- mesuré au test de robustesse.

**Limite.** La licence de `moul_sout` est inconnue, comme celle de NileChat. Le
modèle qui en est tiré reste dans un dépôt privé tant qu'elle n'est pas éclaircie.

---

## 26 novembre 2026 — Fautes, lettres allongées et mots collés : là où le modèle n'est pas robuste

**Question.** ENF-08 vérifie qu'aucune entrée bruitée ne fait planter la
baseline, sans rien dire de la qualité. Que perd le modèle servi quand
l'arabizi n'est pas écrit comme dans TerjamaBench ?

**Mesure.** `python -m evaluation.robustesse_modele`, dans l'image du service,
sur le mélange 3 en int8 tel que servi. Chacun des 14 bruits s'applique seul à
l'arabizi des 850 phrases, avec un tirage semé. Seules les phrases qu'un bruit
modifie entrent dans sa mesure, comparées phrase par phrase à leur sortie
propre. Pour les emojis et la ponctuation ajoutés, la comparaison se fait sans
eux : le modèle n'est pas jugé sur leur recopie. Aucune entrée ne dépasse la
limite de l'API. Le décodage de 8 483 entrées a pris une heure.

| bruit, évaluation | phrases | CER propre → bruité | pires / meilleures | p | exactes perdues / gagnées |
|---|---:|---:|---:|---:|---:|
| faute de frappe, deux lettres voisines échangées | 670 | 0,102 → 0,157 | 467 / 33 | < 0,001 | 164 / 2 |
| lettres allongées, *bzaaaaf* | 675 | 0,103 → 0,178 | 154 / 51 | < 0,001 | 48 / 14 |
| voyelles omises dans un mot, *mzyn* | 659 | 0,102 → 0,135 | 318 / 49 | < 0,001 | 116 / 6 |
| deux mots collés | 522 | 0,103 → 0,135 | 247 / 52 | < 0,001 | 58 / 14 |
| emoji ajouté | 678 | 0,103 → 0,109 | 143 / 99 | 0,006 | 45 / 24 |
| `h` pour `7` | 153 | 0,089 → 0,095 | 34 / 15 | 0,009 | 10 / 3 |
| `5` pour `kh` | 120 | 0,097 → 0,099 | 19 / 8 | 0,05 | 3 / 1 |
| tout en majuscules | 678 | 0,103 → 0,107 | 98 / 81 | 0,23 | 28 / 19 |
| majuscule initiale | 575 | 0,102 → 0,102 | 113 / 101 | 0,45 | 42 / 23 |
| ponctuation répétée | 678 | 0,097 → 0,098 | 108 / 98 | 0,53 | 33 / 27 |
| `sh` pour `ch` | 260 | 0,097 → 0,091 | 27 / 35 | 0,37 | 9 / 2 |
| `x` pour `ch` | 260 | 0,097 → 0,100 | 41 / 35 | 0,57 | 11 / 3 |
| `u` pour `ou` | 79 | 0,093 → 0,098 | 11 / 6 | 0,33 | 2 / 0 |
| `q` pour `9` | 132 | 0,096 → 0,096 | 19 / 21 | 0,88 | 4 / 3 |

Le réglage, 172 phrases, donne le même classement pour les quatre premiers
bruits : 117 / 14 pour la faute, 44 / 18 pour l'allongement, 78 / 21 pour les
voyelles, 61 / 15 pour les mots collés.

**Lecture.** Le modèle tient les conventions d'écriture : `sh`, `x`, `u`, `q`
et la ponctuation ne le dérangent pas, ce qui reflète la variété des graphies
de son corpus. Il ne tient pas les accidents de frappe. Une seule faute dans
une phrase la dégrade dans 70 % des cas et lui fait perdre son exactitude dans
164 cas sur 670.

Trois défaillances se répètent dans les exemples :

- **Emballement.** `AAAAch kifek ?` donne « آاااا… » jusqu'à la longueur
  maximale. Les lettres allongées en produisent 7 sur 847 phrases, un emoji 2.
  Un emoji ou deux mots collés font aussi répéter un segment : « ف سي ڤي ف سي
  ڤي… ».
- **Arrêt prématuré.** Le modèle s'arrête après le premier point d'une entrée à
  plusieurs phrases : 2 des 22 entrées de ce genre sans bruit, en int8, 1 en
  fp32. Omettre des voyelles en coupe 10 de plus. Une seule phrase ainsi coupée
  pèse lourd : les phrases 0825 et 0832 font un quart des erreurs du réglage
  propre. C'est pourquoi ce tableau juge au test du signe, et non au seul CER,
  qu'un bruit qui fait reprendre la phrase coupée semble améliorer.
- **Changement de registre.** Tout en majuscules, la sortie passe à une
  transcription phonétique : قاميجا pour قميجة, والاكين pour ولكن. Une
  majuscule initiale fait perdre des formules : *Laysmehlina* donne لايسمح au
  lieu de الله يسمح.

**Ce que ça entraîne.** Deux voies, à régler sur les 172 phrases de réglage et
à mesurer sur l'évaluation :

- un prétraitement dans le service, sans réentraînement, pour ce qu'une règle
  sûre peut traiter : les lettres répétées, les emojis, et le découpage en
  phrases contre l'arrêt prématuré ;
- un entraînement bruité, pour ce qu'aucune règle ne corrige : les fautes, les
  voyelles omises, les mots collés. L'augmentation de graphies du 12 novembre
  n'avait rien changé sur le test propre, mais elle n'avait pas été mesurée sur
  un test bruité.

---

## 26 novembre 2026 — `moul_sout` apprend au modèle à laisser le français en latin

**Question.** Les 68 152 paires de `moul_sout`, de la parole retranscrite,
améliorent-elles le modèle ? 24 % de ses lignes gardent du latin côté arabe.
Elles avaient été conservées faute de preuve qu'elles nuisent : l'effet devait
se lire après entraînement, dans les sorties restées en latin.

**Expérience.** Celle du 21 novembre, à la base près. Depuis les poids du
mélange 3 : 7 500 pas de plus, optimiseur neuf, taux 1e-4, même recette de
mélange (58,4 % de base, NileChat pour le reste). La base passe de `train.csv`,
186 861 lignes, à `train_v2.csv`, 255 370 lignes : `ajouter_source.py` y a
ajouté 68 509 lignes, `moul_sout` et les 357 paires de DODa-audio, sans toucher
au dev ni au test. L'entraînement a pris 5 h 39. Le modèle prolongé le 21 novembre sert de
témoin : même départ, même durée, sans les nouvelles paires.

| | mélange 3 | prolongé | `moul_sout` |
|---|---:|---:|---:|
| perte de validation | 0,1155 | 0,1136 | 0,1150 |
| réglage, 172 phrases : CER | 0,1179 | 0,1119 | 0,1136 |
| réglage : phrases exactes | 51 | 51 | 56 |
| évaluation, 678 phrases : CER | 0,1033 | 0,1004 | **0,1153** |
| évaluation : phrases exactes | 218 | 214 | 223 |
| évaluation : phrases avec latin | 1 | 1 | **25** |

**Lecture.** Contre le témoin, le CER d'évaluation remonte de 15 %, et autant
de phrases se dégradent qu'il s'en améliore : 88 contre 87. La cause est le
latin : le modèle recopie désormais le français tel quel, là où TerjamaBench
l'écrit en arabe. Il sort *machine learning domaine* pour ماشين لرنينغ ضومين,
*les astronautes*, *système digestif*, *bonne affaire*. Sur les 850 phrases, la
catégorie « latin résiduel » passe de 38 à 407 opérations d'édition, quand le
total ne monte que de 246, de 2 056 à 2 302. Les 25 phrases
touchées viennent de *mixed_language* (12, dont le CER passe de 0,144 à 0,262),
*educational* (8), *incorrect_spellings* (4) et *long_sentences* (1).
Casablanca, dont 16 phrases sortent en latin, passe de 0,129 à 0,211.

**Pourquoi `moul_sout` et pas daa-pairs.** `OiQ/daa-pairs`, déjà dans le corpus
du mélange 3, garde lui aussi du latin dans 29 % de ses cibles, et le mélange 3
ne recopiait pas. L'écart est de degré et de forme. `moul_sout` recopie tels
quels 6,2 % des mots de son arabizi, daa-pairs 3,0 %. Parmi les mots latins les
plus fréquents de ses cibles figurent *donc*, *est*, *que*, *mais* : ce sont des
propositions entières laissées en français. Ceux de daa-pairs, après les
articles, sont des noms isolés : *ambiance*, *normal*, *projet*, *vidéo*. Avec
`moul_sout`, la base passe de 79 920 à 149 516 mots latins côté cible. C'est le
seul ajout qui en porte : les 357 paires de DODa-audio n'en ont aucune, et le
témoin, entraîné sans elles, en est resté à une phrase.

**Hors latin, un gain faible et non établi.** Sur les phrases où aucune des
deux sorties n'a de latin, contre le témoin :

| | CER, prolongé → `moul_sout` | phrases meilleures / pires | p | exactes gagnées / perdues | p |
|---|---:|---:|---:|---:|---:|
| réglage, 164 phrases | 0,1092 → 0,1013 | 27 / 18 | 0,23 | 9 / 4 | 0,27 |
| évaluation, 653 phrases | 0,0959 → 0,0944 | 87 / 64 | 0,07 | 22 / 12 | 0,12 |

Contre le mélange 3, le même écart paraissait significatif, 93 phrases
meilleures contre 65 (p = 0,03) : la durée d'entraînement en expliquait une
partie. Ce que les données ajoutent porte surtout sur les espaces, un défaut
relevé le 21 novembre. Sur ces 817 phrases, les espaces en trop passent de 171 à
121, et les espaces manquants de 76 à 85. Le témoin, lui, n'avait retiré que 5
espaces en trop au mélange 3. Pour ا et ل, en revanche, le modèle en écrit moins
sans en écrire mieux : −28 ا en trop pour +22 manquants, −14 ل en trop pour +13
manquants.

Cette sélection dépend des sorties, puisqu'une phrase recopiée en latin en sort :
c'est un diagnostic, pas une mesure.

Les 5 860 lignes trop longues, conservées elles aussi, ne montrent rien de
nuisible : contre le témoin, le thème *long_sentences* reste à 0,087 contre
0,085, avec 17 phrases meilleures et 13 pires.

**Décision.** Ce modèle n'est pas retenu : la règle du 21 novembre exigeait un
latin stable, et il passe de 1 à 25 phrases. Le service reste sur le mélange 3.

**Ce que ça entraîne.** Le latin côté cible de `moul_sout` n'est plus un soupçon,
c'est une cause mesurée. Il tient dans 16 066 lignes, 23,6 % des paires
retenues. Une reprise identique sans elles dirait ce que vaut le reste de la
source. Le gain à en attendre est faible : hors latin, 1,6 % de CER sur
l'évaluation contre le témoin, sans significativité. Le 21 novembre, un écart
de 2,8 % était déjà resté indétectable.

Les mesures se relancent avec les prédictions des trois modèles :

```bash
python -m evaluation.apparier byt5_moulsout.csv byt5_melange3_prolonge.csv
python -m evaluation.apparier byt5_moulsout.csv byt5_melange3_prolonge.csv --sans-latin
python -m evaluation.apparier byt5_melange3_prolonge.csv byt5_melange3.csv
python -m evaluation.erreurs byt5_moulsout.csv byt5_melange3_prolonge.csv
```

---

## 26 novembre 2026 — ByT5-base demanderait 33 heures de GPU

**Question.** Le modèle *base*, 580 millions de paramètres contre 300 pour
*small*, tient-il dans le budget de Kaggle ?

**Mesure.** 100 pas sur deux T4, au lot effectif de 64 des entraînements
retenus. Au premier essai, *base* a manqué de mémoire ; il est mesuré à 4
phrases par carte et 8 pas d'accumulation.

| | secondes par pas | 15 000 pas, comme le mélange 3 |
|---|---:|---:|
| ByT5-small | 2,76 | 11,5 h |
| ByT5-base | 7,97 | 33 h |

La reprise `moul_sout` confirme le chiffre de *small* : 20 340 s pour 7 500 pas,
soit 2,71 s par pas.

**Décision.** Pas d'entraînement de *base* pour l'instant : 33 heures dépassent
le quota hebdomadaire de GPU, et l'écart que la taille apporterait n'est pas
mesuré. Le budget va d'abord aux données.

---

## 26 novembre 2026 — La confiance dit surtout ce qu'on peut relire en dernier

**Question.** L'interface de validation présente les prédictions les moins sûres
d'abord. Ce classement trouve-t-il les erreurs ? La calibration l'avait vérifié
sur le dev, tiré des mêmes sources que l'entraînement. Ici, on le vérifie sur
les 678 phrases d'évaluation de TerjamaBench, avec la confiance du service tel
qu'il est servi, en int8 : `python -m evaluation.relecture --service URL`. La
relecture est simulée, de la phrase la moins sûre à la plus sûre. Rien n'est
réglé.

**Mesure.** 466 phrases sur 678 sont fausses, soit 68,7 %.

| | AUROC |
|---|---:|
| les 678 phrases | 0,691 |
| sans les 130 mots isolés | 0,776 |
| les mots isolés seuls | 0,658 |

L'AUROC est la probabilité qu'une phrase fausse soit moins sûre qu'une phrase
juste : 0,5 pour le hasard, 1 pour une séparation parfaite.

| sans les mots isolés, 548 phrases | fausses trouvées | erreurs trouvées | fausses parmi les relues |
|---|---:|---:|---:|
| relire les 10 % les moins sûres | 11,9 % | 13,1 % | 92,7 % |
| relire les 20 % les moins sûres | 24,0 % | 25,7 % | 93,6 % |
| relire la moitié la moins sûre | 58,4 % | 64,8 % | 91,6 % |
| au hasard | la part relue | la part relue | 78,5 % |

**Lecture.** Quand près de quatre phrases sur cinq sont fausses, presque toute
relecture en trouve : le haut de la liste fait mieux que le hasard, mais de peu.
La confiance vaut surtout par le bas. Le décile le plus sûr est exact à 77,9 %,
avec un CER de 0,029. Ne pas relire les 10 % les plus sûres ne fait manquer que
3,5 % des phrases fausses et 1,6 % des erreurs de caractère, et le double pour
20 %.

Les mots isolés expliquent une anomalie : ils forment 40 % du décile le moins
sûr, plus souvent exact que les trois suivants. Un mot seul reçoit une confiance
basse et se trouve juste ou faux d'un bloc. TerjamaBench en contient 19 % ; un
service utilisé pour de vraies phrases en recevra sans doute moins.

**Ce que ça entraîne.** L'ordre de l'interface est gardé. La directive veut que
toute prédiction soit validée, et la confiance ne dispense de rien. Elle dit
seulement ce qui peut attendre quand le temps manque : les phrases les plus
sûres.

---

## 26 novembre 2026 — Le service sert le modèle quantifié

**Décision.** La décision du 20 novembre est appliquée : le service charge le
mélange 3, puis quantifie en entier 8 bits 116 de ses 129 couches linéaires. La
tête de sortie et la sortie des feed-forward de l'encodeur restent en pleine
précision. La sélection vit dans `modele/quantification.py`, que la mesure et le
service partagent. `QUANTIFIE=0` sert la pleine précision.

**Vérifié à travers l'API**, sur la même machine, conteneur du service, 678
phrases d'évaluation puis 100 phrases envoyées une à une :

| | fp32 | int8 |
|---|---:|---:|
| CER | 0,1033 | 0,1047 |
| exactitude | 32,2 % | 31,3 % |
| latence médiane d'une phrase | 2,10 s | 1,22 s |
| p90 | 3,64 s | 2,03 s |

Le fp32 retrouve exactement ses chiffres, ce qui valide la comparaison. L'int8
est à 0,1047 contre 0,1042 sur Kaggle : les noyaux entiers diffèrent d'un
processeur à l'autre. La latence baisse de 42 % en médiane et de 44 % au p90,
pour six phrases exactes de moins sur 678.

**La calibration est refaite sur le modèle quantifié**, dans l'image du service,
sur les mêmes 2 000 phrases du dev : le fichier est identique entre les
révisions `ab17817` et `422d77c` du corpus. La quantification déplace les
confiances, médiane 0,9893 contre 0,9906, minimum 0,8752 contre 0,9036. Lues
avec la table du fp32, elles seraient classées 0,06 trop bas en médiane, et 245
phrases du dev au lieu de 190 tomberaient sous le rang 0,10 : 29 % de relectures
en trop. La confiance reste un bon indicateur, avec un CER de 0,125 au premier
décile et de 0,014 au dernier (Spearman +0,388). La calibration porte désormais
sa variante, et le service refuse de démarrer sur la table d'une autre variante
comme d'une autre révision. Le registre enregistre la variante avec la révision.

**La mémoire.** Mémoire résidente du processus du service, lue dans
`/proc/1/status`, après la même charge : 100 requêtes d'une phrase, puis 10 lots
de 64.

| | au démarrage | après la charge | pic |
|---|---:|---:|---:|
| fp32 | 368 Mo | 1 685 Mo | 1 825 Mo |
| int8, première version | 1 852 Mo | 2 045 Mo, après 1 000 requêtes et 10 lots | 2 983 Mo |
| int8, avec `gc.collect()` | 1 156 Mo | 1 370 Mo | 3 009 Mo |

La première version gardait le modèle en pleine précision en mémoire. La
quantification travaille sur une copie, et l'original, dont les modules se
référencent entre eux, n'était pas libéré tant que le ramasse-miettes ne passait
pas. Un `gc.collect()` après la quantification retire 700 Mo au démarrage, et le
service quantifié occupe alors 19 % de moins que le fp32 en régime établi. Il ne
fuit pas : sur 1 000 requêtes, la mémoire n'a pris que 44 Mo, par paliers. Le
défaut qui reste est le pic du démarrage, 3,0 Go, quand original et copie
coexistent : il tient dans les 3,75 Gio de Docker Desktop, sans marge.
Quantifier en place évite la copie mais garde le fichier des poids projeté en
mémoire, 1 580 Mo juste après le chargement.

Le premier relevé, fait avec `docker stats`, donnait 0,9 Gio au fp32 et 2,1 au
int8 : il compte la mémoire du conteneur autrement, et inversait le constat.

**Pour un autre modèle.** Le code ne dépend pas du mélange 3, mais deux choses
en dépendent et seront à refaire si un modèle meilleur le remplace : la
calibration, environ 45 minutes de processeur (README, section Service), et la
confirmation du choix des couches par
`python -m evaluation.quantification --final enc_attention,enc_ffn_entree,dec_attention,dec_ffn_entree,dec_ffn_sortie`.

---

## 25 novembre 2026 — Des paires tirées de darija en écriture arabe n'apporteraient presque rien de ce qui manque

**Question.** `lid-dataset-base` et `fw-darija` offrent des centaines de
milliers de phrases de darija en écriture arabe, sans arabizi en face. En
fabriquer l'arabizi en ferait des paires d'entraînement, comme celles de
NileChat. Avant d'y consacrer du GPU, deux questions : ces textes contiennent-ils
ce qui manque au modèle, et peut-on fabriquer sans GPU un arabizi qui ressemble
à celui des humains ? `python -m evaluation.textes_darija byt5_melange3.csv`.

**Ce qui manque au modèle.** Sur les 850 phrases du test, le mélange 3 rate
1 179 mots de la référence. 199, soit 16,9 %, n'apparaissent ni dans le corpus
du projet ni dans NileChat, et 26,2 % manquent au seul corpus du projet. Le
modèle n'ayant vu qu'un tirage de NileChat, la part réelle est entre les deux.
Les autres mots faux, de 73,8 à 83,1 %, ont été vus à l'entraînement et sont
mal écrits : voyelles, découpage, variantes. Des textes nouveaux ne les visent
pas.

**Ce que les textes en contiennent.**

| | mots faux | jamais vus | présents dans les textes | trois fois ou plus |
|---|---:|---:|---:|---:|
| tout le test | 1 179 | 199 | 135 | 106 |
| Guelmim | 27 | 9 | 5 | 2 |
| Tetouan | 24 | 6 | 3 | 3 |

Si le modèle apprenait chacun des 135 mots présents, il corrigerait 11,5 % de
ses mots faux. C'est un plafond, qu'aucun entraînement n'atteint. Les formes qui
manquent à Guelmim, `تكيم`, `نكيسو`, `الوثة`, n'apparaissent nulle part.

**Volume.** Environ 1,05 million de phrases utilisables, c'est-à-dire courtes,
portant un marqueur du darija et absentes du corpus comme de NileChat :
815 307 de `fw-darija`, 152 246 d'Atlaset, 69 779 de Darija-LID. `fw-darija`
mêle beaucoup d'arabe standard, des prix aux fatwas. Le volume n'est de toute
façon pas ce qui manque : le mélange 3 n'a vu qu'environ 400 000 des 3,28
millions de paires NileChat.

**Arabizi fabriqué sans GPU**, comparé mot à mot à l'arabizi humain du test.

| mots | méthode | CER | identiques |
|---|---|---:|---:|
| connus | graphie la plus fréquente de nos paires | 0,173 | 56,8 % |
| inconnus | règles lettre à lettre | 0,298 | 19,7 % |

La première ligne mesure la variation entre scripteurs, que nul générateur ne
supprime. Les règles s'en écartent sur deux points que l'écriture arabe ne dit
pas : les voyelles brèves (`tlfn` pour `talfan`) et le ك prononcé g (`kbil`
pour `gbil`), qui est justement un trait régional.

**Décision.** Pas de paires fabriquées à partir de ces textes pour l'instant :
le plafond est bas, et les variétés qu'on voulait aider ne sont pas couvertes.
La piste de données reste `moul_sout`, dont les paires existent déjà. (Corrigé le
30 novembre : cette entrée parlait de « vraies paires », mais elles sont
synthétiques, produites avec Gemini.) AtlasIA a accordé l'accès au jeu de 71 112 paires le
25 novembre au soir ; celui de 35 971 paires est encore en attente. Sa fiche ne
dit ni sa provenance ni sa licence.

**Limites.** Le test sert ici de diagnostic, comme pour le budget d'erreur :
rien n'y est choisi. Un mot présent dans `fw-darija` peut y être de l'arabe
standard, `فبها` y figure 351 fois. Le filtre des marqueurs du darija est
sévère et écarte aussi de bonnes phrases sans marqueur.

---

## 25 novembre 2026 — La validation humaine est en place

**Décision.** La directive *Score de confiance et boucle de feedback* est
implémentée telle que conçue le 16 novembre : chaque prédiction du service est
enregistrée dans une base Postgres dédiée avant que la réponse parte, une
interface la fait confirmer, corriger ou écarter, et
`python -m registre.exporter` rend les corrections au format d'entraînement.

**Ce qui a été tranché en cours de route.**

- Base injoignable : **503**, et non une prédiction rendue sans être
  enregistrée, qui échapperait à la validation sans que rien ne le signale.
- Postgres **17.12** et non 18 : la version 18 a déplacé son répertoire de
  données, et un volume monté à l'ancien chemin ne retiendrait rien.
- La normalisation des cibles et les clés de rapprochement passent dans
  `donnees/normalisation.py`, sans dépendance : l'image de validation n'a ni
  pandas ni torch. `make_splits.py` les réexporte, et rien ne change pour les
  autres scripts.
- L'export retire les phrases du jeu de test avec les clés de `make_splits.py`
  et affiche leur nombre. Une phrase de TerjamaBench soumise au service puis
  corrigée fausserait sinon l'évaluation.

**Vérifié.** 54 tests sur SQLite, sans modèle ni serveur. Avec
`docker compose`, une correction survit au redémarrage des conteneurs, l'arrêt
de la base fait rendre 503 au service, qui rend 200 dès qu'elle revient, et
l'export d'une correction écrit une ligne. L'image de validation n'a pas torch.

**Limite mesurée.** Base arrêtée, le 503 arrive en 15 à 18 s pour la première
requête, puis en 8 s. Ce n'est pas le `connect_timeout` de 5 s : le DNS de
Docker met 8 s à répondre que le nom d'un conteneur arrêté n'existe pas, et ce
délai précède la connexion. Raccourcir le délai du résolveur dans le conteneur
(`dns_opt`) n'y change rien, l'attente étant dans le DNS de Docker lui-même.
Aucune prédiction n'échappe au registre pour autant : seule la réponse d'échec
est lente.

---

## 25 novembre 2026 — Les hamzas ne sont pas neutralisées au calcul des métriques

**Constat.** PO-01 annonce qu'au calcul des métriques, et là seulement, les
hamzas sont neutralisées dans la référence comme dans la prédiction. La commande
de mesure ne l'a jamais fait. `normaliser` dans `evaluation/evaluate.py` retire
la vocalisation, convertit `?` et `;` en signes arabes et réduit les espaces,
rien d'autre. Le remplacement de أ, إ et آ par ا n'existe que dans `cle_arabe`,
qui sert à détecter doublons et fuites entre les jeux, jamais à noter. Tous les
chiffres publiés depuis le premier modèle sont donc **stricts** : une hamza qui
diffère compte comme une erreur.

**Mesure.** Mêmes prédictions, mêmes 678 phrases d'évaluation (`prelever`,
`donnees/decouper_test.py`), même `normaliser`, auquel on ajoute des deux côtés
le remplacement de أ, إ et آ par ا :

| | CER | WER | Exactitude |
|---|---:|---:|---:|
| mélange 3, strict | 0,1033 | 38,9 % | 32,2 % |
| mélange 3, hamzas neutralisées | 0,0989 | 37,5 % | 33,9 % |
| baseline, stricte | 0,1699 | 50,4 % | 17,6 % |
| baseline, hamzas neutralisées | 0,1666 | 49,6 % | 18,7 % |

93 références sur 678 portent une hamza. **12 phrases** du mélange 3 ne sont
fausses que par elle, et le plus souvent le modèle y écrit la forme standard
quand la référence ne le fait pas : ألف ريال pour الف ريال, إنستغرام pour
انستغرام.

**Décision.** La mesure stricte reste la mesure principale, pour trois raisons :
- tous les chiffres déjà présentés et publiés le sont sous cette forme ;
- c'est la plus sévère pour le modèle ;
- l'écart avec la baseline change à peine : 14,6 points d'exactitude en
  mesure stricte, 15,2 en neutralisée.

La version neutralisée est donnée en mesure secondaire, comme la table de
DODa-audio. Le cahier des charges n'étant plus modifié, c'est cette entrée qui
fait foi sur ce point : ses chiffres de PO-01 (+0,0034 de CER, +1,3 point
d'exactitude), mesurés sur le premier modèle, décrivent cette mesure
secondaire et non la principale.

---

## 25 novembre 2026 — Devant tous les modèles publics mesurés

**Mesure.** `evaluation/comparer_modeles.py` fait passer les modèles publics de
translittération sur les mêmes phrases de TerjamaBench, par la même mesure.
Mode d'appel choisi sur les 172 phrases de réglage, chiffres sur les 678
d'évaluation :

| système | domaine visé | CER | WER | exactitude |
|---|---|---:|---:|---:|
| **mélange 3 (nous)** | darija marocain | **0,1033** | **38,9 %** | **32,2 %** |
| akachkach, ByT5 | darija | 0,2477 | 48,1 % | 24,3 % |
| baseline, dictionnaire et règles | darija marocain | 0,1699 | 50,4 % | 17,6 % |
| Haitam03, mT5 | darija marocain | 0,3121 | 65,4 % | 10,0 % |
| AtlasIA, Transformer, mot par mot | darija marocain | 0,2929 | 69,0 % | 9,9 % |
| masterofaudio, ByT5, mot par mot | arabe du Golfe | 0,2499 | 73,2 % | 9,3 % |
| Khenafif, mBART | darija algérien | 0,6055 | 93,0 % | 0,4 % |

Le mT5 de Haitam03, entraîné sur `doda_synthetic`, une de nos sources, a été
mesuré le 26 novembre avec son préfixe documenté, `transliterate_latin_darija: `.
Il reste loin derrière, à 0,3867 de CER sur le réglage et 0,3121 sur
l'évaluation, trois fois le nôtre.

**Trois pièges, et ce qu'ils auraient fait conclure.**

- **Le modèle d'AtlasIA est entraîné sur des mots.** Appelé sur des phrases
  entières, il paraissait à 0,78 de CER ; mot par mot et en minuscules, il est
  à 0,30 sur le réglage. Son tokenizer ne distingue pas une coupure dans un mot
  d'une limite de mots, et il perd des mots, `daba` par exemple.
- **Les poids partagés.** Un T5 sauvegardé par transformers 4 avec
  `tie_word_embeddings=False` n'écrit ses plongements qu'une fois, et
  transformers 5 réinitialise ceux qu'il ne trouve pas : le modèle aurait
  produit du charabia. Le script relie ces matrices, et lit les clés dans le
  fichier lui-même plutôt que dans le rapport de chargement.
- **Le préfixe d'entrée.** Deux modèles n'en documentent aucun : le meilleur de
  six essais est gardé, et leur score peut être un peu sous-estimé.

**Ce que ça entraîne.** Nous ne sommes pas passés à côté d'un modèle public
déjà meilleur. Le score d'AtlasIA ne tranche pas la question d'un petit
Transformer dédié : il est plombé par son tokenizer et son entraînement sur des
mots isolés, sans contexte.

---

## 22 novembre 2026 — Le WER rejoint les deux métriques imposées

**Constat.** Le cadrage impose d'optimiser l'exactitude de phrase et le CER. Les
deux se sont contredits sur le modèle prolongé : meilleur CER, moins de phrases
exactes. Et le problème que décrit le cadrage est un vocabulaire fragmenté, or
aucune des deux ne mesure au niveau du mot : l'exactitude perd toute une phrase
pour une lettre, le CER dilue un mot entièrement faux.

**Décision.** Les trois métriques sont rapportées, et **le WER départage deux
modèles quand l'exactitude et le CER se contredisent.**

| 678 phrases d'évaluation | baseline | mélange 3 |
|---|---:|---:|
| exactitude de phrase | 17,6 % | 32,2 % |
| CER | 0,1699 | 0,1033 |
| WER | 0,5042 | 0,3891 |

**Écartées après mesure.** La part de mots ramenés à une seule forme est la plus
proche de l'objectif, mais elle ne repose que sur 80 mots du jeu de test, et un
modèle qui ramènerait toutes les variantes vers une forme fausse y serait
parfait. L'exactitude à la convention près redéfinit ce qui est juste, et reste
un outil de diagnostic. Le taux de lettres dans le bon alphabet est déjà à
99,9 %. La latence n'est pas une métrique à optimiser : c'est une contrainte du
cadrage, vérifiée sur le modèle final.

---

## 21 novembre 2026 — DODa-audio n'apporte que 360 paires, et non 3 668

**Correction.** Le journal du 12 novembre annonçait 3 668 paires nouvelles, et
leur intégration était attendue comme un apport au corpus. Ce chiffre est faux.
Il soustrayait les 8 697 paires de la V3 *restées sous son nom* après la fusion
aux 12 365 paires du nouveau dépôt. Or la fusion avait retiré de la V3 ses
doublons avec DODa-10K et `doda_synthetic` : ces paires étaient déjà dans le
corpus, sous le nom d'une autre source.

| les 12 365 paires distinctes de DODa-audio | paires |
|---|---:|
| déjà dans la V3 | 11 505 |
| nouvelles par rapport à la V3, mais déjà dans le train via `doda_synthetic` | 338 |
| idem, via DODa-10K | 95 |
| même paire déjà dans le dev | 9 |
| partagent un côté avec le dev, donc interdites à l'entraînement | 16 |
| partagent un côté avec le test, donc interdites à l'entraînement | 42 |
| **vraiment nouvelles** | **360** |

Ces 360 paires font 0,19 % de l'entraînement, ont deux mots en médiane, et 207
d'entre elles sont marquées `conflit`.

**Décision.** Pas de nouvelle version du corpus pour elles seules, et pas
d'entraînement : un tel apport serait indétectable, l'expérience précédente
montrant qu'un écart bien plus grand reste dans le bruit. Elles seront intégrées
avec la prochaine vraie source.

**Ce que ça entraîne.** Une source s'ajoute désormais par
`donnees/ajouter_source.py`, et plus en relançant `make_splits.py`, qui tire le
dev parmi toutes les phrases : une seule ligne ajoutée renouvellerait tout le
dev, ferait évaluer les modèles existants sur du déjà vu, et rendrait les pertes
de validation incomparables. Le nouvel outil recopie le train, garde le dev et le
test intacts, et rend compte de chaque ligne écartée.

---

## 21 novembre 2026 — Prolonger le mélange 3 : un gain trop faible pour être établi

**Question.** La perte de validation du mélange 3 baissait encore à son dernier
contrôle. Le modèle gagne-t-il à apprendre plus longtemps ?

**Expérience.** Depuis les poids du mélange 3 au pas 15 000, sur le même fichier
de 960 000 lignes : 7 500 pas de plus, optimiseur neuf, taux 1e-4, échauffement
de 5 %, décroissance linéaire jusqu'à zéro, graine de tirage décalée. Soit 5 h 43
de GPU. C'est un nouveau cycle de taux et non un run de 22 500 pas d'un seul
tenant. La reprise complète du Trainer a d'abord été essayée : les poids se
rechargeaient, mais Adam fusionné refusait le premier pas.

| | mélange 3 | prolongé |
|---|---:|---:|
| perte de validation | 0,1155 | 0,1136 |
| réglage, 172 phrases : CER | 0,1179 | 0,1119 |
| réglage : phrases exactes | 51 | 51 |
| évaluation, 678 phrases : CER | 0,1033 | 0,1004 |
| évaluation : phrases exactes | 218 | 214 |
| évaluation : phrases avec latin | 1 | 1 |

**Test apparié**, phrase par phrase, test du signe :

| | exactes gagnées / perdues | p | phrases meilleures / pires | p |
|---|---:|---:|---:|---:|
| réglage | 4 / 4 | 1,00 | 20 / 14 | 0,39 |
| évaluation | 8 / 12 | 0,50 | 63 / 54 | 0,46 |

**Lecture.** Le CER baisse sur les deux jeux, mais aucun des deux écarts, ni sur
l'exactitude ni sur le sens de variation des phrases, ne se distingue du hasard.
Le gain est réparti sur presque toutes les catégories d'erreurs, de 2126 à 2056
opérations d'édition sur les 850 phrases : voyelles longues −26, autres
consonnes −16, espaces −15, clitiques −6. C'est la signature d'un effet de durée,
pas d'un mécanisme corrigé. La perte qui se stabilise en fin de cycle (0,1138
puis 0,1136) ne prouve pas un plafond, le taux y arrivant à zéro.

**Décision.** La règle fixée avant la mesure est remplie : perte de phrases
exactes non significative, plus de phrases améliorées que dégradées, latin
stable. Le modèle prolongé devient donc le candidat à livrer. Mais cette règle
était faible, puisqu'elle n'exigeait pas que le gain soit significatif, et il ne
l'est pas. **Il n'est donc pas republié pour l'instant** : publier impose de
refaire la calibration et la mesure de quantification, un travail à faire une
fois, pour un modèle nettement meilleur. Le service reste sur le mélange 3.

**Ce que ça entraîne.** Allonger l'entraînement seul n'est pas le levier
principal : la priorité passe aux données. À budget égal de 15 000 pas, les
prochaines recettes se comparent au mélange 3.

La ventilation montre aussi une asymétrie : le modèle écrit trop d'espaces (179
en trop, 80 manquants), trop de ل collés ou isolés (129 contre 74) et trop de ا
(318 contre 178). Elle a été relevée sur les 850 phrases : toute correction qui
la viserait devra être réglée sur les 172 phrases de réglage seulement.

---

## 20 novembre 2026 — La quantification est retenue, sans sa tête ni la sortie des feed-forward de l'encodeur

**Ce que ça renverse.** Le cahier des charges avait écarté la quantification :
l'entier 8 bits sur toutes les couches linéaires multipliait le CER par 3,8.
Le cadrage du projet demande pourtant un modèle quantifié et à faible latence.
Plutôt que de juger la méthode d'un bloc, on a cherché où se logeait la
dégradation (`evaluation/quantification.py`).

**Sélection**, groupe par groupe, sur les 172 phrases de réglage, sur processeur :

| groupe quantifié seul | couches | CER / fp32 |
|---|---:|---:|
| attention de l'encodeur | 48 | 1,00 |
| entrée des feed-forward de l'encodeur | 24 | 1,00 |
| **sortie des feed-forward de l'encodeur** | 12 | **1,19** |
| attention du décodeur | 32 | 1,01 |
| entrée des feed-forward du décodeur | 8 | 1,02 |
| sortie des feed-forward du décodeur | 4 | 0,95 |
| **tête de sortie (`lm_head`)** | 1 | **2,03** |

Deux groupes portent toute la dégradation. La tête de sortie, une seule couche,
double le CER : c'est elle qui choisit chaque octet, et la moindre perte de
précision s'y lit directement. La sortie des feed-forward de l'encodeur est le
défaut connu de la famille T5. La même couche dans le décodeur, elle, supporte
l'entier 8 bits. Le 0,95 du décodeur est du bruit sur 172 phrases.

Une hypothèse a été contredite au passage : quantifier « tout sauf la sortie
des feed-forward » restait à ×2,03, parce que la tête y était incluse. C'est le
découpage par groupe qui a désigné les vrais coupables.

**Mesure finale**, une seule fois, sur les 678 phrases d'évaluation :

| | taille | CER | exactitude | latence médiane | p90 |
|---|---:|---:|---:|---:|---:|
| baseline | — | 0,1699 | 17,6 % | — | — |
| fp32 | 1 199 Mo | 0,1033 | 32,2 % | 0,990 s | 1,913 s |
| **quantifié, 116 couches sur 129** | **493 Mo** | **0,1042** | **31,4 %** | **0,616 s** | **1,138 s** |

**Décision.** Le service servira le modèle quantifié : 2,4 fois plus léger,
38 % plus rapide en médiane et 40 % au p90, pour +0,9 % de CER relatif et
−0,8 point d'exactitude, soit environ cinq phrases sur 678. La latence est
mesurée sur deux cœurs Kaggle, plus lents que les quatre de la mesure du
16 novembre ; seul le rapport entre les deux lignes compte.

**Ce que ça entraîne.** La confiance du modèle quantifié n'est pas celle du
modèle fp32 : la calibration doit être refaite sur lui avant qu'il soit servi,
sans quoi le rang renvoyé serait faux. `torch.ao.quantization` est annoncé
comme retiré au profit de `torchao` ; il fonctionne encore avec torch 2.12.1,
la version de l'image, qui reste figée.

---

## 16 novembre 2026 — Le service tient son contrat, et l'API ne coûte presque rien

**Mesure.** Le service est lancé sur Kaggle, sur processeur (4 cœurs), avec le
mélange 3 à la révision `96a5860`, et appelé en HTTP. Les phrases sont tirées
comme dans `evaluation/mesures.py` : 200 phrases du jeu de test, graine 42.

| | phrase seule, médiane | p90 | lot de 16, médiane | p90 | par phrase en lot |
|---|---:|---:|---:|---:|---:|
| premier modèle, sans API (cahier des charges) | 0,866 s | 1,863 s | 15,194 s | 19,962 s | 0,835 s |
| mélange 3, à travers l'API | 0,934 s | 2,321 s | 12,605 s | 23,162 s | 0,788 s |

**Lecture.** L'écart de médiane, 0,07 s, réunit le coût de l'API et celui du
changement de modèle : il borne donc le premier, négligeable devant le
décodage. Le p90 des lots repose sur huit lots et reste indicatif. Sur
processeur, le lot demeure un faible levier, 0,788 s par phrase contre 0,934
seule, ce que le cahier des charges avait établi.

Contre le vrai modèle, le contrat est tenu : sorties complètes, ordre du lot
conservé, même sortie et même confiance pour une phrase seule ou dans un lot
(0,9968 dans les deux cas), refus à 422 d'une entrée vide ou trop longue,
Swagger servi. La limite de 191 octets ne refuse aucune des 850 phrases du jeu
de test.

**Ce que ça entraîne.** Sur processeur, environ une seconde par phrase, et
2,3 s pour une sur dix : c'est suffisant pour l'interface d'annotation, qui
présente les phrases une à une. Un lot de 64, le maximum accepté, prendrait
de l'ordre de cinquante secondes : un usage par lots soutenu demande un GPU.

---

## 15 novembre 2026 — Le modèle publié se charge avec Transformers 5, que le service fige

**Constat.** Au chargement, Transformers signale que la configuration demande de
lier la tête de sortie aux plongements, que les deux matrices diffèrent dans le
fichier, et qu'il ne les lie donc pas. Le `config.json` publié porte
`tie_word_embeddings: true`, à la racine comme dans `modèles_S/`, alors que
`google/byt5-small` porte `false`.

**Mesure.** Rechargé avec `false`, le modèle perd aussi le lien entre les
plongements de l'encodeur et du décodeur et la matrice partagée, que la
sauvegarde n'a écrite qu'une fois. Transformers 5 les signale manquants et les
réinitialise au hasard : les cinq phrases d'essai sortent vides. Avec `true`,
les sorties sont celles de la fiche du modèle, et les poids relus sont
identiques aux poids envoyés.

**Décision.** Le `config.json` publié n'est pas modifié : pour ce fichier et
Transformers 5, `true` est la valeur juste. L'entraînement et le service figent
`transformers==5.20.2`, version de Kaggle avec laquelle le modèle a été
entraîné et vérifié. Une version 4.x n'a pas été essayée ; elle lierait
vraisemblablement la tête de sortie aux plongements, et n'est pas prise en
charge.

**Ce que ça ne change pas.** Les confiances mesurées jusqu'ici en chargeant le
modèle depuis Hugging Face l'ont été avec le chargement juste.

---

## 15 novembre 2026 — Le troisième mélange devient le meilleur modèle

**Décision.** Le mélange 3 — 42 % de nilechat, corpus d'origine vu trois fois,
tirage par longueur, 15 000 pas — remplace le modèle de référence.

| sur 678 phrases | CER | exactitude | phrases avec latin |
|---|---:|---:|---:|
| baseline déterministe | 0,1699 | 17,6 % | 13 |
| référence | 0,1087 | 29,4 % | 4 |
| mélange 1 : 50 %, 1,5× | **0,1016** | 29,6 % | 7 |
| mélange 2 : 33 %, 3× | 0,1089 | 31,4 % | 2 |
| **mélange 3 : 42 %, 3×** | 0,1033 | **32,2 %** | **1** |

Meilleure exactitude mesurée, latin réduit à une phrase — la référence du jeu de
test en porte une aussi —, et un CER à 0,0017 du meilleur, soit −5 % par
rapport à la référence. Le mélange 1 garde le meilleur CER mais laisse du
français en latin dans sept phrases.

**Pourquoi ce résultat est plus solide que les précédents.** Le mélange 3 ne
diffère du mélange 2 que par la part de nilechat : même exposition au corpus
d'origine, même tirage par longueur. Le facteur confondant signalé dans
l'entrée précédente n'existe pas entre ces deux-là.

| catégorie | mélange 2 | mélange 3 | écart |
|---|---:|---:|---:|
| voyelles longues | 760 | 722 | −38 |
| espaces et agglutination | 274 | 254 | −20 |
| hamzas | 126 | 113 | −13 |
| latin résiduel | 18 | 13 | −5 |

Monter la part de nilechat de 33 à 42 % fait revenir les voyelles longues, et
le latin reste au plancher. Le modèle à deux variables de l'entrée précédente
se confirme, sans biais cette fois.

Les 38 opérations récupérées représentent 42 % de ce que le mélange 2 avait
perdu. Aucune courbe n'est tirée de là : le point à 50 % vient du mélange 1,
qui diffère aussi par le tirage et par l'exposition au corpus d'origine.

La perte de validation baisse à chaque contrôle, 0,1372 puis 0,1203 puis
0,1155, la plus basse des quatre runs. Aucun n'a convergé.

**Suite.** Le point 50/50 avec trois passages, qui devrait récupérer le reste
des voyelles sans perdre le latin. Il demande 17 520 pas, soit 12 h 40, au-delà
d'une session : il faudra une reprise sur point de sauvegarde, et le quota
hebdomadaire de la semaine en cours ne suffit plus.

---

## 14 novembre 2026 — Deux variables, deux effets, observés dans les deux sens

**Ce qui a été fait.** Un second mélange, conçu pour corriger la régression du
premier : le corpus d'origine rendu à ses **trois passages**, avec les mêmes
280 320 lignes de nilechat. Il faut pour cela 13 140 pas, qui ne tenaient pas
dans une session au rythme du premier mélange, 4,31 s par pas.

Le tirage des lots par longueur, écrit pour l'occasion, a ramené le pas à
**2,55 s**. Mesuré avant de s'engager, par un essai de 150 pas : la section
précédente avait vu plusieurs estimations de vitesse démenties. Il a fallu
l'écrire plutôt que l'emprunter, l'argument `group_by_length` ayant disparu de
la version de `transformers` installée sur Kaggle.

**Le résultat, sur les 678 phrases d'évaluation.**

| | CER | exactitude |
|---|---:|---:|
| référence | 0,1087 | 29,4 % |
| mélange 1 : 50 % de nilechat, origine 1,5× | **0,1016** | 29,6 % |
| mélange 2 : 33 % de nilechat, origine 3× | 0,1089 | **31,4 %** |

Les deux métriques imposées divergent : le second mélange a la meilleure
exactitude jamais mesurée, et un CER revenu au niveau de la référence.

**Ce qui explique la divergence.** Les deux runs, lus ensemble, se comportent
comme une expérience à deux variables.

| | part de nilechat | origine | voyelles longues | latin résiduel |
|---|---:|---:|---:|---:|
| mélange 1, contre la référence | 50 % | 1,5× | **−90** | +40 |
| mélange 2, contre le mélange 1 | 33 % | 3× | +91 | **−53** |

**Chaque variable déplace exactement la catégorie qu'on lui attribuait, et
dans les deux sens.** La part de nilechat commande la cohérence des voyelles
longues : ses cibles, produites par un même modèle, sont écrites de façon
homogène. L'exposition au corpus d'origine commande la translittération du
français : ce sont ses phrases qui l'enseignent. Le second mélange laisse du
français en latin dans 2 phrases, contre 7 au premier et 4 à la référence.

C'est ce qui distingue ce résultat d'une corrélation : l'effet apparaît quand
on monte la variable, et disparaît quand on la baisse.

**Ce qui a été écarté en chemin.** Les phrases longues se dégradent nettement
(CER de 0,0737 à 0,1164 sur ce thème). Trois sorties y montraient un arrêt
prématuré, une boucle et une transcription lettre à lettre, ce qui suggérait
un modèle instable. **Le comptage systématique l'a démenti** : une boucle par
modèle sur les trois, une seule troncature. La dégradation est diffuse, et
s'explique plus simplement par la baisse de la part de nilechat, faite de
phrases longues.

La sélection prématurée d'un point de sauvegarde est écartée aussi : la perte
de validation baisse à chaque contrôle, 0,1399, 0,1234 puis 0,1173, et c'est le
dernier point qui a été retenu.

Enfin, trois tranches affichaient un CER identique au dix-millième d'un run à
l'autre. Vérifié : 516 prédictions sur 850 sont communes aux deux modèles, ce
qui rend ces égalités plausibles. Ce n'était pas une erreur de copie.

**Facteur confondant.** Le second mélange diffère du premier par le tirage par
longueur en plus de la proportion. La lecture ci-dessus repose sur le fait que
chaque catégorie a bougé dans le sens prédit par la proportion ; elle ne
démontre pas que le tirage est neutre. Les runs suivants tirant tous par
longueur, ils se compareront entre eux sans ce biais.

**Suite.** Viser les deux effets à la fois : origine 3× et forte part de
nilechat. Le point exact, 50/50, demande 17 520 pas, soit 12 h 40, hors
session. 15 000 pas donnent 42 % de nilechat en 10 h 50.

---

## 14 novembre 2026 — Le mélange avec nilechat améliore le CER de 6,5 %

**Résultat.** Premier gain mesuré depuis l'entraînement initial, sur les 678
phrases d'évaluation.

| modèle | CER | exactitude |
|---|---:|---:|
| ByT5, corpus d'origine | 0,1087 | 29,4 % |
| ByT5, augmentation de graphies | 0,1085 | 29,5 % |
| **ByT5, mélange avec nilechat** | **0,1016** | **29,6 %** |

**Protocole.** Budget identique à la référence : 8 760 pas de 64. Mélange
50/50, si bien que le corpus d'origine n'est vu que **1,5 fois au lieu de 3,0**,
et que 8,9 % du candidat seulement est montré. C'était délibéré : un gain obtenu
avec moins d'exposition aux bonnes données ne peut venir que du candidat.

Le lot par carte est passé de 16 à 8, avec 4 pas d'accumulation au lieu de 2.
Les phrases longues de nilechat — 91 octets en médiane contre 21 pour
`doda_synthetic` — saturaient la mémoire au premier pas. Le lot effectif reste
64, ce que le script imprime désormais.

**Le corpus.** `UBC-NLP/nilechat-arabizi-mor` n'a pas de colonne arabe ; il a
été joint à sa source `nilechat-lhv-mor` sur les identifiants. L'autre source,
`fw-edu`, a été écartée : texte web éducatif massivement en arabe standard, où
le modèle de translittération avait parfois **traduit** vers le darija au lieu
de translittérer. 3 282 816 paires au final, alignées à 99,8 % au niveau de la
phrase. **Leur arabizi est produit par un modèle de langue**, et ne doit jamais
être présenté comme écrit par des humains.

Mesuré avant tout entraînement : **40,7 %** du vocabulaire absent de notre
corpus y figure, quand toutes nos sources sont à 0 %. La distance orthographique
au jeu de test, 1,507, est à 0,790 de la ponctuation ; hors ponctuation, l'écart
côté cible n'est que de 0,071.

Au mélange, la purge a retiré **628 fuites vers le jeu de test** et 134 029
doublons internes, avec des chiffres identiques d'un run à l'autre.

**Licence.** La source arabe est en CC-BY-ND, qui interdit de distribuer une
œuvre dérivée. Le fichier de paires ne se publie pas ; seul le script
d'extraction l'est.

**Où est le gain.** Voyelles longues, −90 opérations, soit **78 % du gain**. La
catégorie que l'augmentation de graphies n'avait pas su bouger. Ponctuation et
espaces, −30 chacune.

**Ce qui ne s'est pas passé comme prévu.** Le vocabulaire manquant ne progresse
que de 23,0 à 26,1 % de mots retrouvés, contre 73,4 à 74,6 % pour les mots déjà
connus : le gain porte sur l'écriture de mots connus, rendue plus cohérente, et
non sur du vocabulaire neuf. Le modèle n'ayant vu que 8,9 % du candidat, la
couverture mesurée sur l'ensemble n'a pas pu agir.

Deux prédictions démenties au passage. La ponctuation devait se dégrader à
cause des virgules de nilechat, présentes dans 79,3 % de ses phrases ; elle
s'améliore. Et le gain devait se concentrer sur les formes inconnues.

**Une régression réelle.** Le modèle laisse davantage de français en latin —
`kan9ra l'informatique f la fac` rendu `كنقرا l'informatique ف la fac` — soit 7
phrases au lieu de 4 et +40 opérations. Hypothèse non vérifiée : moins
d'exposition au corpus d'origine, qui porte les exemples de translittération du
français.

**Une régression apparente.** Tetouan affiche +25 % de CER. C'est **7
opérations sur 48 phrases**, portées par trois mots isolés : du bruit, pas un
résultat.

**Suite.** Rendre au corpus d'origine ses trois passages et montrer davantage
de nilechat — les deux problèmes ont ce même remède. L'obstacle est le temps :
4,31 s par pas avec le lot réduit, et ce run a duré environ 10 h 30 pour une
limite de session à 12 h.

---

## 14 novembre 2026 — Le profil orthographique est redéfini

**Correction.** La mesure de distance orthographique au jeu de test a été
réécrite dans `profil_corpus.py`, sur dix traits nommés, et recalculée pour
toutes les sources. Son classement **contredit** une mesure antérieure qui
plaçait `daa-pairs` comme la source la plus proche du jeu de test : elle en est
ici l'une des plus lointaines, à 1,087, et `doda_synthetic` la plus proche, à
0,229.

L'ancienne mesure n'avait pas été écrite et ne peut être reproduite. Les deux
séries ne doivent pas être citées ensemble ; seule la nouvelle fait foi.

---

## 12 novembre 2026 — Le réordonnancement des hypothèses est écarté

**Décision.** Le décodage glouton reste la méthode de production. Quatre
sélections ont été essayées, toutes moins bonnes.

| sélection | CER | exactitude |
|---|---:|---:|
| **décodage glouton** | **0,1087** | **29,4 %** |
| première hypothèse du faisceau | 0,1158 | 30,5 % |
| consensus, sans réglage | 0,1143 | 25,5 % |
| mélange réglé sur le dev | 0,1138 | 28,8 % |
| mélange réglé sur le test | 0,1163 | 26,7 % |
| choix parfait (plafond) | 0,0622 | 54,3 % |

**Ce que ça établit.** L'information *est* dans le faisceau : la référence exacte
y figure pour 54,3 % des phrases, et le modèle n'en choisit que 30,5 %. Mais
aucun signal non supervisé ne la distingue — ni la vraisemblance du modèle, ni
l'accord entre hypothèses, ni la fluidité en bigrammes.

Le premier échec avait été attribué à la distribution du jeu de réglage. Cette
explication est **réfutée** : régler sur un prélèvement du jeu de test donne
0,1163, soit pire que régler sur le développement. Le CER de réglage, 0,1149,
est proche de celui d'évaluation, ce qui écarte aussi le surajustement.

**Condition de réouverture.** Un réordonnanceur appris sur des exemples
étiquetés de la bonne distribution. Il en existe 172, ce qui est trop peu. La
piste est donc bloquée sur la campagne d'annotation, et avec un plafond à 24
points d'exactitude elle mérite d'être rouverte dès que possible.

---

## 12 novembre 2026 — Un jeu de réglage est prélevé sur TerjamaBench

**Décision.** 20 % du jeu de test, soit 172 phrases, deviennent un jeu de
réglage. Les 678 restantes sont la seule base d'évaluation.

**Motif mesuré.** Le jeu de développement issu de `make_splits.py` vient des
sources d'entraînement, et le modèle y atteint **0,0473 de CER contre 0,1146 sur
le test**. Toute décision de sélection réglée dessus l'était sur une
distribution où le problème n'existe pas.

**Pourquoi 20 %.** À 50 %, Nador tomberait à 11 phrases et Guelmim à 13, et
l'analyse par variété régionale — qui a produit le principal résultat du projet
— deviendrait du bruit. À 20 % elles gardent 17 et 20 phrases. Le prélèvement
est stratifié sur le couple thème et variété : chaque strate ressort entre
19,0 % et 22,2 %.

**Conséquence.** Les chiffres publiés avant cette date portaient sur 850
phrases et ne sont pas comparables.

| | avant, sur 850 | **désormais, sur 678** |
|---|---:|---:|
| baseline | 0,1735 / 18,2 % | **0,1699 / 17,6 %** |
| ByT5 | 0,1093 / 29,2 % | **0,1087 / 29,4 %** |

---

## 12 novembre 2026 — La table de normalisation externe n'est pas retenue

**Décision.** La table phonétique vers conventionnel extraite de
`atlasia/DODa-audio-dataset` n'est pas appliquée à la métrique principale. Elle
est publiée comme mesure secondaire.

**Mesure.** 1 999 substitutions attestées, tirées de 12 052 phrases que les mêmes
annotateurs ont écrites sous deux orthographes. Appliquée des deux côtés : +3,5
points d'exactitude au modèle, +4,6 à la baseline, pour un CER dégradé de
0,1087 à 0,1105.

**Motifs.** Elle améliore une métrique imposée et dégrade l'autre, ce qui rend
l'arbitrage indéfendable. Elle est tirée d'un corpus et appliquée à un autre.
Et elle n'est pas nécessaire pour conclure, l'écart entre modèle et baseline se
conservant dans les deux régimes.

**Ce qu'elle apporte quand même.** Elle établit que 3,5 points de ce qu'on
compte comme erreurs sont des variantes que des annotateurs indépendants
tiennent pour équivalentes. C'est un plafond de convention chiffré de
l'extérieur.

---

## 12 novembre 2026 — DODa-audio remplace sa variante V3

**Décision.** `donnees/extraction/extract_doda_audio.py` tire
`atlasia/DODa-audio-dataset` à la place du CSV de la V3 récupéré à la main.

**Vérification.** Les 8 697 paires conservées de la V3 s'y retrouvent toutes,
aucune perte, et **3 668 s'y ajoutent**. Licence MIT.

*Corrigé le 21 novembre : ce chiffre est faux, 360 paires seulement sont
nouvelles pour le corpus. Voir l'entrée de cette date.*

**Effet de bord.** C'était la dernière source sans script. Le pipeline est
intégralement reproductible, ce qu'exige ENF-04.

---

## 12 novembre 2026 — L'augmentation de graphies ne change rien

**Résultat nul**, et il faut l'écrire ainsi plutôt que négatif.

**Protocole.** Corpus porté de 186 861 à 498 290 lignes par permutation de
graphies arabizi attestées, la cible n'étant jamais touchée. Entraînement à
**budget de calcul constant** : 8 760 pas dans les deux cas, donc chaque phrase
arabe vue exactement 3,0 fois, la seule variable changée étant le nombre de
graphies par phrase.

**Mesure.** CER 0,1085 contre 0,1087 pour la référence, et la catégorie visée
n'a pas bougé. **Le classement entre les deux runs s'inverse selon qu'on mesure
sur 850 ou sur 678 phrases** : l'écart est du bruit.

**Ce que ça élimine.** Varier la graphie de l'entrée n'apprend rien au modèle.
L'hypothèse de départ — « les données ne contiennent aucune variation » — était
d'ailleurs fausse : au niveau du mot, un mot fréquent s'écrit de 2 façons en
médiane.

---

## 12 novembre 2026 — Le budget d'erreur est décomposé au niveau du mot

**Ce que ça corrige.** La ventilation par caractère attribuait 43,5 % des
erreurs aux voyelles longues. Au niveau du mot, elles n'en pèsent que **14,1 %**
du coût : la plupart de ces caractères sont des débris à l'intérieur de mots
entièrement faux.

| | part du coût |
|---|---:|
| mot différent | 47,9 % |
| découpage différent | 38,0 % |
| variante de voyelle longue | 14,1 % |

64,6 % des mots sont déjà exactement justes.

**Deux plafonds de convention mesurés.** Canoniser les variantes orthographiques
gagne 2,1 points d'exactitude ; ignorer les espaces en gagne 3,9, 33 phrases sur
850 ne différant de la référence que par leurs frontières de mots. Les deux
laissent le CER inchangé.

**Ce qui reste.** 22,9 % des mots faux sont des formes **jamais vues** dans le
corpus, concentrées sur Guelmim (158,7 ‰) et Tetouan (108,4 ‰) contre 19,1 ‰ à
Marrakech. C'est une lacune de couverture lexicale, pas de répartition : on ne
suréchantillonne pas des mots absents.

---

## 5 novembre 2026 — Premier entraînement de ByT5

**Résultat.** CER 0,1087 et 29,4 % d'exactitude contre 0,1699 et 17,6 % pour la
baseline déterministe entraînée sur les mêmes données. 8 760 pas, 7 h 38, deux
cartes T4.

**Défaut principal, trouvé en lisant les erreurs une par une.** Le modèle
remplace systématiquement la forme régionale par la forme majoritaire :
`bit` devient بغيت au lieu de بيت, le futur tétouanais `عـ` devient le `غـ`
casablancais, `شني` devient `شنو`. Il normalise le dialecte par-dessus la
translittération, ce qu'aucune exigence ne demande.

Sur les 21 phrases de Nador, le nombre d'opérations d'édition reste de 47 pour
la baseline comme pour le modèle. Sept heures et demie d'entraînement n'y ont
corrigé aucun caractère.

---

## Ce qui est au cahier des charges et n'est pas repris ici

Les arbitrages PO-01 à PO-06 — convention orthographique de sortie, alternance
codique française, éléments non lexicaux, stratégie de corpus, score de
confiance, taille du modèle et décodage — ainsi que l'état du jeu de test et
l'écart assumé sur son registre.
