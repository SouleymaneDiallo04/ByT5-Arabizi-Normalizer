# État de l'art

Cette page répond à la directive du cadrage, qui demande à chaque groupe de
justifier ses choix techniques et ses données par une étude de l'existant. Elle
présente les travaux utiles au projet, ce que nous en avons retenu et ce qui
reste ouvert.

**Méthode.** Recherche faite fin novembre 2026 : articles scientifiques, fiches
de modèles et de jeux de données. Elle est ciblée, et non exhaustive. Les
chiffres cités ont été vérifiés dans l'article, la page du projet ou le résumé
d'origine. Le signe † indique que seul le résumé était accessible. **Les
scores d'articles différents ne se comparent pas** : les dialectes, les jeux de
test, les unités (mots ou phrases) et les conventions d'écriture changent. Seul
le [tableau de comparaison](#etat-comparaison) mesure des modèles sur les mêmes
phrases.

## Pourquoi la tâche est difficile

L'arabizi n'a pas de règles d'écriture, et les dialectes arabes n'ont pas
d'orthographe officielle. Habash et al. (2018) relèvent 27 façons d'écrire un
même mot égyptien en ligne. Ils ajoutent que, fautes de frappe involontaires
mises à part, aucune orthographe d'un mot dialectal ne peut être dite
« incorrecte ».

La difficulté est donc des deux côtés :

- **en entrée**, un mot peut s'écrire de nombreuses façons en lettres latines ;
- **en sortie**, plusieurs écritures arabes peuvent être acceptables.

Deux réponses existent. La première est de fixer une convention. **CODA** (Habash
et al., 2012) puis **CODA\*** (Habash et al., 2018) proposent une orthographe
conventionnelle, la seconde pour 28 villes, dont Rabat. L'autre est d'accepter
plusieurs références à l'évaluation : voir [plus bas](#etat-evaluation).

**Notre choix.** Nous suivons la convention implicite de TerjamaBench, notre jeu
de test (PO-01). Nous n'avons pas trouvé de corpus marocain apparié, de
l'arabizi à l'écriture arabe, qui suive CODA. L'adopter obligerait à réécrire
les références du test, qui ne serait plus externe.

## De l'arabizi à l'écriture arabe

| Travail | Variété | Approche | Résultat annoncé |
|---|---|---|---|
| Darwish (2014) | arabe standard et dialectes | correspondances apprises et modèle de langue | 88,7 % de conversions justes |
| Al-Badrashiny et al. (2014) | arabe dialectal romanisé | translittération automatique | non repris ici |
| Bies et al. (2014) | SMS et messagerie | corpus parallèle annoté arabizi-arabe | ressource |
| Shazal et al. (2020) | égyptien | séquence-à-séquence, détection et conversion ensemble | 80,6 % de mots justes |
| Hajbi et al. (2025) † | marocain | Transformer au niveau des caractères, plus de 33 000 paires **de mots** | 93 % de mots justes, CER 4,73 % |
| Ait Elouli et al. (2026) † | marocain | règles phonétiques, aller-retour et reclassement par un petit modèle de langue | 92 % de mots justes, sur 210 000 mots |

Trois points nous concernent directement.

- **Les variantes comptent comme des erreurs.** Darwish (2014) note qu'environ un
  tiers de ses erreurs sont des variantes d'orthographe ou de morphologie de la
  référence.
- **Les mots isolés sont une autre tâche que les phrases.** Le premier article
  marocain du tableau s'appuie sur des paires de mots, le second est évalué sur
  des mots. Leurs résultats ne se comparent pas aux nôtres. Sur l'évaluation,
  notre modèle mélange 3 atteint 73,1 % de sorties exactes sur 130 mots isolés,
  contre 22,4 % sur 548 phrases : une seule erreur suffit à rendre une phrase
  fausse. Nous n'avons pas pu mesurer leurs systèmes sur nos phrases.
- **Certains systèmes simplifient l'entrée.** Shazal et al. (2020) la mettent en
  minuscules et ramènent les répétitions à deux caractères. Notre cahier des
  charges ne prévoit aucun prétraitement de ce type (PO-03). S'en écarter
  demanderait une décision mesurée.

## Les ressources marocaines

- **DODa** (Outchakoucht et Es-Samaali, 2021 et 2024) est une ressource ouverte
  darija-anglais, qui contient des variantes d'écriture. Sa deuxième version
  compte plus de 100 000 entrées, dont des dizaines de milliers de phrases, en
  écritures latine et arabe.
- **DODa-10K** vient des travaux sur Atlas-Chat (Shang et al., 2025). Les auteurs
  décrivent l'écriture arabe de DODa comme **convertie automatiquement**
  (« *automatically converted Arabic script* »), puis DODa-10K comme relu par des
  locuteurs natifs. Cette précision compte pour nous : voir
  [Ce que cette étude change](#etat-suites).
- **NileChat** (El Mekki et al., 2025) adapte un modèle de langue à l'égyptien et
  au marocain. Les auteurs convertissent en arabizi une partie de leurs données
  générées : 0,5 million d'exemples pour le marocain. Nous utilisons
  leurs données publiées, donc des paires **synthétiques**. Leurs licences
  (CC-BY-NC et CC-BY-ND) interdisent de publier notre corpus de paires.
- **TerjamaBench** (AtlasIA) compte 850 entrées en arabizi, en darija et en
  anglais. Elles ont été préparées à la main par 16 annotateurs et 14
  relecteurs, tous marocains. Le jeu a été conçu pour évaluer la **traduction**.
  Nous utilisons ses colonnes arabizi et darija pour évaluer la
  **translittération**, avec une seule référence par phrase.
- **Normalisation de l'orthographe.** Tachicart et Bouzoubaa (2021) † construisent
  un lexique de variantes marocaines sans supervision. Leur travail vise
  l'orthographe des textes en ligne, pas la conversion depuis l'arabizi.

**Notre choix.** Le cadrage suggère un corpus parallèle synthétique. Plus de 90 %
des lignes de notre corpus le sont, comme les paires de NileChat, mais
l'évaluation porte sur un jeu écrit par des humains et absent de l'entraînement.

## Pourquoi ByT5

ByT5 (Xue et al., 2022) lit et produit directement des octets UTF-8, sans
vocabulaire de mots ou de sous-mots. Il se distingue ainsi de mT5, dont il reprend
l'architecture avec peu de changements. Trois résultats de l'article appuient le
choix suggéré par le cadrage :

| Question | Résultat publié |
|---|---|
| Translittération (jeu Dakshina) | en version *small*, CER de **9,8 %** pour ByT5, contre 20,7 % pour mT5 |
| Résistance au bruit | ByT5 perd moins que mT5 sous les bruits testés, qu'ils soient appris ou non |
| Taille | sur Dakshina, aucune version plus grande ne fait nettement mieux que *small* : CER de 9,6 à 10,6 % |

**Son coût.** Les séquences d'octets sont plus longues. L'article mesure une
inférence jusqu'à 10 fois plus lente dans le pire des cas. La latence est donc un
enjeu direct du projet : c'est une raison de choisir *small*, de quantifier le
modèle et de décoder sans recherche en faisceau.

(etat-comparaison)=
## Comparaison sur nos phrases

Les modèles publics retenus en novembre 2026 passent sur les mêmes 678 phrases
d'évaluation et par la même mesure. Leur mode d'appel a été choisi sur les 172
phrases de réglage. Le script est `evaluation/comparer_modeles.py`, et le détail
dans le {doc}`journal des décisions <decisions>`.

| Système | Visait | CER ↓ | WER ↓ | Exactitude ↑ |
|---|---|---:|---:|---:|
| **ByT5, mélange 3 (nous)** | darija marocain | **0,1033** | **38,9 %** | **32,2 %** |
| Baseline, dictionnaire et règles | darija marocain | 0,1699 | 50,4 % | 17,6 % |
| akachkach, ByT5 | darija | 0,2477 | 48,1 % | 24,3 % |
| masterofaudio, ByT5, mot par mot | arabe du Golfe | 0,2499 | 73,2 % | 9,3 % |
| AtlasIA, Transformer, mot par mot | darija marocain | 0,2929 | 69,0 % | 9,9 % |
| Haitam03, mT5 | darija marocain | 0,3121 | 65,4 % | 10,0 % |
| Khenafif, mBART | darija algérien | 0,6055 | 93,0 % | 0,4 % |

Ces chiffres ne disent rien de la valeur d'un modèle sur le domaine pour lequel
il a été conçu : certains visent d'autres dialectes ou des mots isolés. La fiche
d'**ArabiziKit**, un système hybride découvert pendant cette recherche, donne un
CER de 18,0 à 23,5 % selon la configuration sur son propre jeu marocain. Il n'a
pas encore été mesuré sur nos phrases.

(etat-evaluation)=
## Évaluer une langue sans orthographe

Le cadrage demande l'exactitude de phrase et le CER. Avec une seule référence, ces
mesures pénalisent aussi les variantes correctes. Deux travaux en reconnaissance
vocale de dialectes arabes traitent ce problème :

- **Le MR-WER** compte un mot comme juste s'il figure dans l'une de plusieurs
  références. Avec cinq annotateurs, pour un système de reconnaissance de
  l'égyptien, le WER allait de 76,4 à 80,9 % selon la référence, et tombe à 53 %
  avec les cinq (Ali, Magdy et Renals, 2015). Une autre étude trouve 39,7 % au
  lieu de 71,4 % en moyenne pour l'égyptien, et 45,9 % au lieu de 80,1 % pour le
  nord-africain (Ali et al., 2015).
- **WERd** (Ali et al., 2017) compare la sortie à la référence en acceptant des
  variantes d'écriture trouvées automatiquement sur Twitter. Après une analyse
  manuelle, ses auteurs le jugent plus adapté que le WER aux dialectes.

Ces baisses montrent qu'une part des erreurs d'un WER à référence unique peut
venir de la référence. Elles ne disent pas quelle part des nôtres est dans ce
cas : la tâche et les données sont différentes.

**Notre choix.** La mesure stricte reste la principale : elle est reproductible et
comparable d'un modèle à l'autre. Nos mesures plus tolérantes, qui neutralisent
des conventions d'écriture, ne remplacent pas plusieurs références humaines. Elles
peuvent confondre des mots différents. Le cadrage ne demande pas de campagne
d'annotation. Les validations humaines du service pourraient, à terme, fournir
d'autres écritures acceptées.

## Résister au bruit

Belinkov et Bisk (2018) montrent que de petites fautes suffisent à dégrader
fortement des systèmes de traduction neuronale. Deux de leurs résultats, obtenus
avec un modèle à base de caractères, sont importants pour nous :

1. Entraîné sur un type de bruit, il y résiste mieux, mais **ce gain ne s'étend
   pas aux autres grandes familles de bruit**. Un mélange de bruits protège
   surtout de ceux qu'il contient.
2. **Seuls les modèles entraînés sur de vraies fautes humaines** traduisent
   raisonnablement les textes qui en contiennent. Les auteurs n'ont pas réussi à
   reproduire toute leur richesse avec des fautes artificielles.

De son côté, l'article de ByT5 mesure ce modèle sous des bruits jamais appris. Il
résiste bien aux changements de casse, mais d'autres bruits lui coûtent beaucoup.

**Ce que nous observons.** Notre expérience (branche `robustesse`, journal du
30 novembre) va dans le même sens. Un modèle entraîné avec trois types de fautes
progresse significativement sur ces trois fautes, mais sur aucune des trois autres
que nous avons testées. La casse, elle, n'est pas sans effet : une majuscule
initiale augmente la part des sorties que notre détecteur signale comme écrites
en phonétique.

## Réduire et accélérer le modèle

Le cadrage demande un modèle quantifié. Dettmers et al. (2022) montrent, sur de
très grands modèles, que quelques activations de très forte amplitude suffisent à
ruiner la précision d'une quantification 8 bits ordinaire. Elles deviennent
systématiques à partir de 6,7 milliards de paramètres. ByT5-small en a environ
300 millions : leur résultat **n'explique donc pas, à lui seul, ce que nous
mesurons**. Il justifie surtout de vérifier la quantification couche par couche,
au lieu de la supposer sans effet.

**Notre choix.** Les couches à quantifier ont été choisies par groupe, sur les
phrases de réglage. La configuration servie en quantifie 116 sur 129. Le journal
décrit les mesures, et la branche `robustesse` réexamine ce choix.

(etat-suites)=
## Ce que cette étude change

1. **DODa-10K est à examiner en priorité.** Nos mesures (branche `robustesse`)
   montrent que sa cible arabe est presque toujours phonétique, et que 86,9 % de
   ses lignes ont le même arabizi qu'une ligne d'une autre source, avec une cible
   différente. La conversion automatique décrite par Shang et al. (2025) est une
   **explication probable**. Elle ne prouve pas que cette source dégrade notre
   modèle : seul un entraînement sans elle pourra le montrer.
2. **Un bruit fabriqué ne suffit pas à prouver la robustesse.** Une amélioration
   se mesure aussi sur des fautes absentes de l'entraînement, puis, quand elles
   existeront, sur de vraies fautes. Le registre de validation peut en fournir.
3. **Le WER à référence unique est à lire avec prudence.** Nous donnons toujours
   le CER, le WER et l'exactitude ensemble.
4. **ArabiziKit est à ajouter à la comparaison**, sur les mêmes phrases.

## Limites

- Cette étude n'est pas exhaustive. Elle détaille peu les travaux sur le tunisien
  et l'algérien, et ceux qui ne portent que sur la détection de l'arabizi.
- Nous n'avons pas eu accès au texte complet de trois articles, signalés par †.
- Les données du modèle évoluent : certaines expériences citées sont encore sur
  la branche `robustesse`, et non dans la version servie.

## Références

**Translittération de l'arabizi**

- Ait Elouli, A., Ouahi, H., Cherrat, E. M. et Bekkar, A. (2026). *From Arabizi to
  Arabic script: auto-supervised transliteration for Moroccan Darija using
  lightweight phonetic-semantic embeddings*. International Journal of Speech
  Technology. [doi:10.1007/s10772-025-10247-4](https://doi.org/10.1007/s10772-025-10247-4) †
- Al-Badrashiny, M., Eskander, R., Habash, N. et Rambow, O. (2014). *Automatic
  Transliteration of Romanized Dialectal Arabic*. CoNLL, p. 30-38.
  [W14-1604](https://aclanthology.org/W14-1604/)
- Bies, A. et al. (2014). *Transliteration of Arabizi into Arabic Orthography:
  Developing a Parallel Annotated Arabizi-Arabic Script SMS/Chat Corpus*. ANLP,
  p. 93-103. [W14-3612](https://aclanthology.org/W14-3612/)
- Darwish, K. (2014). *Arabizi Detection and Conversion to Arabic*. ANLP,
  p. 217-224. [W14-3629](https://aclanthology.org/W14-3629/)
- Hajbi, S., Amezian, O., Ziyad, M., El Kaime, I., Korchiyne, R. et Chihab, Y.
  (2025). *Transformer-based model for moroccan Arabizi-to-Arabic
  transliteration using a semi-automatic annotated dataset*. International
  Journal of Information Management Data Insights.
  [doi:10.1016/j.jjimei.2025.100351](https://doi.org/10.1016/j.jjimei.2025.100351) †
- Shazal, A., Usman, A. et Habash, N. (2020). *A Unified Model for Arabizi
  Detection and Transliteration using Sequence-to-Sequence Models*. WANLP,
  p. 167-177. [2020.wanlp-1.15](https://aclanthology.org/2020.wanlp-1.15/)
- ArabiziKit, fiche du modèle :
  [rabeeeehh/arabizi-kit-model](https://huggingface.co/rabeeeehh/arabizi-kit-model)

**Orthographe et évaluation des dialectes**

- Ali, A., Magdy, W. et Renals, S. (2015). *Multi-Reference Evaluation for
  Dialectal Speech Recognition System: A Study for Egyptian ASR*. WANLP,
  p. 118-126. [W15-3213](https://aclanthology.org/W15-3213/)
- Ali, A., Magdy, W., Bell, P. et Renals, S. (2015). *Multi-Reference WER for
  Evaluating ASR for Languages with No Orthographic Rules*. ASRU.
  [doi:10.1109/ASRU.2015.7404847](https://doi.org/10.1109/ASRU.2015.7404847)
- Ali, A., Nakov, P., Bell, P. et Renals, S. (2017). *WERd: Using Social Text
  Spelling Variants for Evaluating Dialectal Speech Recognition*.
  [arXiv:1709.07484](https://arxiv.org/abs/1709.07484)
- Habash, N., Diab, M. et Rambow, O. (2012). *Conventional Orthography for
  Dialectal Arabic*. LREC, p. 711-718. [L12-1328](https://aclanthology.org/L12-1328/)
- Habash, N. et al. (2018). *Unified Guidelines and Resources for Arabic Dialect
  Orthography*. LREC. [L18-1574](https://aclanthology.org/L18-1574/)
- Tachicart, R. et Bouzoubaa, K. (2021). *Moroccan Data-Driven Spelling
  Normalization Using Character Neural Embedding*. Vietnam Journal of Computer
  Science, 8(2), p. 113-131.
  [doi:10.1142/S2196888821500044](https://doi.org/10.1142/S2196888821500044) †

**Ressources et modèles pour la darija**

- El Mekki, A., Atou, H., Nacar, O., Shehata, S. et Abdul-Mageed, M. (2025).
  *NileChat: Towards Linguistically Diverse and Culturally Aware LLMs for Local
  Communities*. EMNLP, p. 10967-10991.
  [2025.emnlp-main.556](https://aclanthology.org/2025.emnlp-main.556/)
- Outchakoucht, A. et Es-Samaali, H. (2021). *Moroccan Dialect -Darija- Open
  Dataset*. [arXiv:2103.09687](https://arxiv.org/abs/2103.09687)
- Outchakoucht, A. et Es-Samaali, H. (2024). *The Evolution of Darija Open
  Dataset: Introducing Version 2*.
  [arXiv:2405.13016](https://arxiv.org/abs/2405.13016)
- Shang, G. et al. (2025). *Atlas-Chat: Adapting Large Language Models for
  Low-Resource Moroccan Arabic Dialect*. LoResLM, p. 9-30.
  [2025.loreslm-1.2](https://aclanthology.org/2025.loreslm-1.2/). Passage cité lu
  dans la [version arXiv](https://arxiv.org/abs/2409.17912).
- TerjamaBench, AtlasIA :
  [présentation](https://huggingface.co/blog/imomayiz/terjama-bench) et
  [données](https://huggingface.co/datasets/atlasia/TerjamaBench)

**Modèles, bruit et quantification**

- Belinkov, Y. et Bisk, Y. (2018). *Synthetic and Natural Noise Both Break Neural
  Machine Translation*. ICLR. [arXiv:1711.02173](https://arxiv.org/abs/1711.02173)
- Dettmers, T., Lewis, M., Belkada, Y. et Zettlemoyer, L. (2022). *LLM.int8():
  8-bit Matrix Multiplication for Transformers at Scale*. NeurIPS.
  [arXiv:2208.07339](https://arxiv.org/abs/2208.07339)
- Xue, L. et al. (2022). *ByT5: Towards a Token-Free Future with Pre-trained
  Byte-to-Byte Models*. TACL, 10, p. 291-306.
  [2022.tacl-1.17](https://aclanthology.org/2022.tacl-1.17/)
