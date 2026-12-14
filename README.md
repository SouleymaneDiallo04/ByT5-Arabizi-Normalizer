# ByT5-Arabizi-Normalizer

*Normalisation de l'arabizi marocain vers l'écriture arabe avec ByT5*

[![Documentation](https://readthedocs.org/projects/byt5-arabizi-normalizer/badge/?version=latest)](https://byt5-arabizi-normalizer.readthedocs.io/)
![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![Statut](https://img.shields.io/badge/statut-en%20d%C3%A9veloppement-orange)

## Introduction

<p align="center">
  <img src="docs/_static/images/Podcast_Maroc_im.png" alt="Illustration du projet" width="100%">
</p>

### Contexte

Le darija est la langue de communication quotidienne au Maroc, mais il est peu écrit de façon formelle. Sur les réseaux sociaux et les messageries, il est très souvent écrit en **arabizi** : des lettres latines complétées par des chiffres qui représentent des sons absents du latin (`3` pour ع, `7` pour ح, `9` pour ق). Cette écriture n'a pas de norme : chacun écrit comme il prononce, selon ses habitudes et son clavier.

Or la plupart des outils de traitement automatique de l'arabe attendent de l'écriture arabe, et les ressources disponibles pour le darija sont bien plus rares que pour l'arabe standard ou le français. Tant que ces messages restent en arabizi, ils sont difficiles à exploiter.

### Problématique

> **Comment convertir de façon fiable un message en arabizi marocain, bruité et non standardisé, y compris lorsqu'il mêle du français, vers du darija écrit en caractères arabes, alors que les données parallèles disponibles sont peu nombreuses, hétérogènes et en grande partie synthétiques ?**

Quatre difficultés rendent la tâche non triviale :

- **Une écriture sans norme.** Un même mot s'écrit de plusieurs façons (`merci`, `mersi`, `mrc`), et un même caractère latin peut correspondre à plusieurs lettres arabes : `ga3` s'écrit ڭاع alors que `ghanmchiw` s'écrit غانمشيو.
- **Une cible elle aussi variable.** L'orthographe du darija en caractères arabes n'est pas standardisée : dans `Haitam03/doda_synthetic`, `ngoulik` apparaît sous la forme نڭوليك dans la sortie brute d'un modèle et نقوليك dans la version corrigée. Il faut fixer une convention.
- **Le mélange avec le français.** Les locuteurs insèrent des mots et expressions françaises (`l'adresse`, `stp`, `application`) qu'un modèle ne connaissant pas ces cas risque de déformer.
- **Des données limitées et inégales.** Les sources existantes ont des conventions différentes et plus de 90 % des lignes collectées sont synthétiques. Notre seul arabizi de test écrit par des humains, TerjamaBench, compte 850 phrases.

### Ce que nous avons construit

- **Un modèle de normalisation**, ByT5-small affiné en séquence-à-séquence. Il reçoit une phrase en arabizi et l'écrit en darija, en caractères arabes. ByT5 traite le texte octet par octet, sans vocabulaire fermé : une faute de frappe ou un mot jamais vu ne sont pas « hors vocabulaire ».
- **Un corpus d'entraînement** rassemblé à partir de sources publiques, nettoyé, dédoublonné et purgé des phrases du test.
- **Une évaluation reproductible** contre une baseline (dictionnaire et règles) et des modèles publics.
- **Un service REST** quantifié, documenté par Swagger et conteneurisé avec Docker. Il donne une confiance entre 0 et 1 à chaque prédiction.
- **Une validation humaine** : avec `docker compose`, chaque prédiction est enregistrée en base et attend une décision. Les corrections forment un registre d'erreurs, exportable pour le réentraînement.

Le projet change l'alphabet ; il ne traduit pas le darija et n'identifie pas le dialecte.

### Résultats

678 phrases d'évaluation de TerjamaBench, absentes de l'entraînement. Le cadrage demande d'augmenter l'exactitude de phrase et de réduire le CER ; le WER complète ces deux métriques.

| Système | CER ↓ | WER ↓ | Exactitude de phrase ↑ |
|---|---:|---:|---:|
| Baseline, dictionnaire et règles | 0,1699 | 50,4 % | 17,6 % |
| ByT5, mélange 3, servi jusqu'au 14 décembre | 0,1033 | 38,9 % | 32,2 % |
| **ByT5, `questions`, servi** | **0,0915** | **34,3 %** | **33,6 %** |

Les modèles sont mesurés en pleine précision. Face au mélange 3, `questions` réduit le CER et le WER, et ces deux écarts sont établis. Son gain d'exactitude ne l'est pas : changer la seule graine d'un entraînement peut la déplacer de 1,5 point. `questions` a été entraîné sans DODa-10K, dont les cibles sont écrites autrement, et avec les « ? » rétablis dans DODa-audio : il ne perd aucun « ? » tapé (voir l'[article](docs/article.md)).

Le service sert `questions` **quantifié en entier 8 bits** : son CER est de 0,0935 et son exactitude de phrase de 34,2 %. L'évaluation compare chaque sortie à une seule référence. Une autre écriture correcte compte donc comme une erreur : la darija n'a pas d'orthographe officielle. **L'[article](docs/article.md)** donne la méthode, les intervalles de confiance, les expériences qui n'ont pas fonctionné et les limites. L'[état de l'art](docs/project/etat-de-lart.md) situe ces résultats et compare le modèle à cinq modèles publics sur les mêmes phrases. Les modèles et les expériences, y compris les échecs, sont décrits dans la [documentation](https://byt5-arabizi-normalizer.readthedocs.io/) et son journal des décisions.

## Architecture

Trois conteneurs isolés : le service, une base de données dédiée et l'application web, pour essayer le modèle et valider ses prédictions.

```mermaid
flowchart LR
    client["Client de l'API"] -->|"POST /normaliser"| api
    subgraph compose["docker compose"]
        api["<b>api</b> :8000<br/>FastAPI et ByT5 int8"] -->|"chaque prédiction"| base[("<b>base</b><br/>PostgreSQL")]
        validation["<b>validation</b> :8001<br/>pages HTML"] -->|"décisions"| base
    end
    validateur["Validateur"] -->|"confirme, corrige, écarte"| validation
    base -.->|"export à la main,<br/>sans les phrases du test"| train["corpus de<br/>réentraînement"]
```

Les diagrammes détaillés sont dans [`docs/project/architecture.md`](docs/project/architecture.md) : niveaux C4, parcours d'une prédiction, validation, données et boucle de réentraînement. Ils s'affichent dans la documentation en ligne.

## Données

| Source | Lignes | Nature |
|---|---|---|
| [`DrIAmed/darija-youtube-dataset`](https://huggingface.co/datasets/DrIAmed/darija-youtube-dataset) | 2 706 | Transcriptions de vidéos YouTube |
| [`MBZUAI-Paris/DODa-10K`](https://huggingface.co/datasets/MBZUAI-Paris/DODa-10K) | 10 000 | Corpus de référence |
| [`OiQ/daa-pairs`](https://huggingface.co/datasets/OiQ/daa-pairs) | 112 814 | Synthétique (généré par LLM) |
| [`Haitam03/doda_synthetic`](https://huggingface.co/datasets/Haitam03/doda_synthetic) | 64 260 | Synthétique, arabizi bruité |
| [`atlasia/DODa-audio-dataset-V3`](https://huggingface.co/datasets/atlasia/DODa-audio-dataset-V3) | 11 517 | Transcriptions d'enregistrements |
| **Total (avant nettoyage)** | **201 297** | |
| **Après fusion et nettoyage** | **196 770** | |

Chaque fichier produit suit le même schéma :

| Colonne | Contenu |
|---|---|
| `id` | Identifiant unique, préfixé selon la source |
| `darija` | Phrase en écriture arabe |
| `transliteration` | La même phrase en arabizi |
| `source` | Jeu de données d'origine |

Le corpus est publié sur Hugging Face : <https://huggingface.co/datasets/sawti-nlp/darija-arabizi-corpus>
(dépôt privé pour l'instant ; l'accès doit être accordé aux encadrants, ou le dépôt passé en public.)

## Structure du dépôt

Les scripts sont rangés selon l'étape qu'ils servent : construire le corpus,
entraîner, mesurer.

```
.
├── donnees/                        # construire le corpus
│   ├── extraction/                 # une source publique par script
│   │   ├── extract_darija.py           # DrIAmed/darija-youtube-dataset
│   │   ├── extract_doda.py             # MBZUAI-Paris/DODa-10K
│   │   ├── extract_daa_pairs.py        # OiQ/daa-pairs
│   │   ├── extract_doda_synthetic.py   # Haitam03/doda_synthetic
│   │   ├── extract_doda_audio.py       # atlasia/DODa-audio-dataset
│   │   ├── extract_nilechat.py         # UBC-NLP/nilechat, joint à sa source arabe
│   │   └── seed_lexicon.py             # amorce du lexique de mots français
│   ├── merge_all.py                # fusion, nettoyage, dédoublonnage
│   ├── make_splits.py              # jeu de test et découpage train / dev
│   ├── decouper_test.py            # jeu de réglage prélevé dans le test
│   ├── augmenter.py                # augmentation par graphies attestées
│   ├── ajouter_source.py           # nouvelle source au train, dev et test intacts
│   ├── normalisation.py            # normalisation et clés communes, sans dépendance
│   ├── conflict_detector.py        # export des lignes en conflit, pour relecture
│   ├── split_file.py               # découpage de cet export en plusieurs fichiers
│   ├── retirer_source.py           # copie d'un fichier d'entraînement sans une source
│   ├── restaurer_questions.py      # remet le ؟ d'un « ? » tapé, dans les cibles
│   ├── bruiter_entrainement.py     # copies bruitées ajoutées à l'entraînement
│   ├── harmoniser.py               # deux conventions d'écriture, cibles ou sorties
│   ├── melanger.py                 # mélange avec un corpus candidat, à budget fixe
│   └── profil_corpus.py            # profil d'un candidat avant entraînement
├── modele/                         # entraîner
│   ├── baseline.py                 # baseline déterministe, règles et table de mots
│   ├── baseline_lexique.py         # variante de la baseline avec lexique
│   ├── train_byt5.py               # affinage de ByT5
│   ├── quantification.py           # quantification int8, commune à la mesure et au service
│   └── inference.py                # décodage et confiance, communs aux mesures et au service
├── evaluation/                     # mesurer
│   ├── evaluate.py                 # CER et exactitude, commande unique
│   ├── erreurs.py                  # ventilation des erreurs par catégorie
│   ├── mesures.py                  # décodage, confiance, quantification, latence
│   ├── quantification.py           # choix des couches à quantifier
│   ├── choix_int8.py               # règle du choix entre 116 et 129 couches int8
│   ├── comparer_modeles.py         # comparaison aux modèles publics
│   ├── predire_test.py             # prédictions d'un checkpoint précis
│   ├── questions.py                # un gain vient-il de ؟ justes retirés ?
│   ├── questions_tapees.py         # un « ? » tapé devient-il un ؟ ?
│   ├── verdict_graine.py           # applique la règle de l'expérience sur la graine
│   ├── verdict_entrainements.py    # applique les règles de questions et de bruit5
│   ├── relecture.py                # la confiance trouve-t-elle les erreurs ?
│   ├── textes_darija.py            # valeur de paires tirées de textes en darija
│   ├── oracle.py                   # diagnostic du classement des hypothèses
│   ├── reordonner.py               # réordonnancement des hypothèses
│   └── test_robustesse.py          # contrôle de recette ENF-08
├── service/                        # servir
│   ├── api.py                      # API REST, OpenAPI et Swagger
│   ├── normaliseur.py              # le modèle, chargé une fois
│   ├── calibration.py              # rang calibré de la confiance (PO-05)
│   ├── calibrer.py                 # calcule service/calibration.json
│   ├── verifier_chaine.py          # 21 contrôles de la pile docker compose
│   ├── client.py                   # client Python de l'API, pour des textes entiers
│   └── config.py                   # modèle, révision, limites
├── registre/                       # base des prédictions et des décisions
│   ├── schema.py                   # tables et vue registre_erreurs
│   ├── depot.py                    # lecture et écriture, commun au service et à l'interface
│   └── exporter.py                 # export pour le réentraînement, sans le jeu de test
├── validation/                     # interface de validation humaine
│   ├── app.py                      # pages et contrôle des décisions
│   ├── gabarits/                   # pages HTML
│   └── Dockerfile                  # image de l'interface, sans PyTorch ni modèle
├── tests/                          # tests, sans modèle ni réseau
├── docs/                           # documentation (Sphinx, Read the Docs)
│   ├── article.md                  # article : méthode, résultats, limites
│   ├── references.bib              # bibliographie commune
│   ├── figures/                    # mesures et figures calculées de l'article
│   └── service/api.md              # guide de l'API
├── MODEL_CARD.md                   # carte du modèle publié sur Hugging Face
├── requirements.txt                # dépendances des données et de l'évaluation
├── requirements-train.txt          # dépendances de l'entraînement
├── requirements-service.txt        # dépendances du service
├── requirements-validation.txt     # dépendances de l'interface de validation
├── Dockerfile                      # image du service
├── compose.yaml                    # service, base et interface
├── .readthedocs.yaml
└── .gitignore
```

**Tous les scripts se lancent depuis la racine du dépôt, en module :**

```bash
python -m evaluation.erreurs apres.csv avant.csv
```

Et non `python evaluation/erreurs.py`, qui échouerait : les scripts s'importent
les uns les autres d'un dossier à l'autre, et seul le lancement en module, depuis
la racine, rend ces imports résolubles. Les fichiers de données sont lus et
écrits dans le répertoire courant, donc à la racine également.

## Fusion et nettoyage

`merge_all.py` empile les cinq fichiers et produit `darija_all.csv`. Il retire les
lignes vides, les consignes de génération restées dans la cible et les doublons de
paires, puis ajoute des colonnes de contrôle. Le texte lui-même n'est pas réécrit :
seuls les espaces sont normalisés, car c'est ce texte qui servira à l'entraînement.

| Colonne ajoutée | Contenu |
|---|---|
| `key_ar`, `key_la` | Clés de comparaison : ponctuation, vocalisation et variantes de lettres neutralisées |
| `conflit` | Un même arabizi reçoit des cibles arabes divergentes selon la source |
| `suspect` | Les deux côtés de la paire ne se correspondent manifestement pas |

Les lignes marquées sont **conservées** et non supprimées. Deux cas ne se traitent
pas de la même façon : une même phrase arabe écrite de plusieurs façons en arabizi
est la variation que le modèle doit apprendre, alors qu'un même arabizi associé à
des cibles divergentes est une incohérence entre conventions de sources. L'arbitrage
du second cas dépend de la convention orthographique encore à fixer.

## Jeu de test et découpage

`make_splits.py` produit `train.csv` (186 861 lignes), `dev.csv` (9 799) et
`test_real.csv` (850), et garantit trois choses :

- **Le jeu de test est [`atlasia/TerjamaBench`](https://huggingface.co/datasets/atlasia/TerjamaBench)**, seul arabizi écrit par des humains dont nous disposons, le reste du corpus étant à plus de 90 % produit par des modèles. Il est réservé à l'évaluation.
- **Aucune phrase ne traverse deux blocs.** Le découpage porte sur la clé de phrase et non sur les lignes, et 110 lignes du corpus qui recoupaient le jeu de test ont été retirées.
- **Le `dev` ne contient aucune référence ambiguë**, puisqu'il sert à la mise au point.

Une colonne `darija_norm` s'ajoute : la cible débarrassée de la vocalisation,
avec le point d'interrogation en arabe. `darija` reste intact à côté. Ces deux
écarts représentaient 27 % des cibles d'entraînement contre 0,7 % de celles du
jeu de test, donc autant d'erreurs de caractères sans erreur de langue.

Les limites du jeu de test, sa taille et la discipline de son usage sont décrites
dans la [documentation](https://byt5-arabizi-normalizer.readthedocs.io/).

## Prérequis

| Pour | Il faut |
|---|---|
| la chaîne complète (service, base, interface) | **Docker** avec Compose v2, sans installer Python. Versions utilisées : Docker 29.4 et Compose 5.1. Prévoir au moins **4 Go de mémoire** pour Docker, le service montant à 3 Go au démarrage, et au moins **10 Go de disque** : les trois images font près de 5 Go, et leur construction demande de la place en plus |
| construire l'image du service | un **jeton Hugging Face** ayant accès au modèle privé `sawti-nlp/byt5-arabizi-normalizer` |
| les scripts de données et d'évaluation, et les tests | **Python 3.13**, la version utilisée pour les tests et les images. Les dépendances de chaque usage sont dans les fichiers `requirements*.txt` |
| l'entraînement | un GPU. Les entraînements retenus ont tourné sur deux T4, sur Kaggle : ByT5-small demande environ 11 h 30 pour 15 000 pas |

## Variables d'environnement

Toutes ont une valeur par défaut, sauf `HF_TOKEN` et `DATABASE_URL`. `docker compose` fixe `DATABASE_URL` et ne transmet que les variables de `compose.yaml` : pour changer un autre réglage du service ainsi lancé, ajouter la variable à sa section `environment`.

**Service, base et interface**

| Variable | Défaut | Rôle |
|---|---|---|
| `HF_TOKEN` | aucun | jeton Hugging Face. Avec Docker, il ne sert qu'à construire l'image et n'y reste pas ; sans Docker, il sert à télécharger le modèle privé |
| `REGISTRE_MOT_DE_PASSE` | `registre` | mot de passe de PostgreSQL, lu par `compose.yaml` à la création de la base. À changer avant le premier démarrage, hors simple essai local, et sans caractère spécial : il est placé dans une adresse |
| `DATABASE_URL` | aucune | adresse du registre. Obligatoire pour l'interface et l'export. **Sans elle, le service répond mais n'enregistre rien : les prédictions échappent à la validation humaine** |
| `MODELE` | `sawti-nlp/byt5-arabizi-normalizer` | dépôt Hugging Face ou dossier du modèle |
| `MODELE_REVISION` | révision de `questions` | révision exacte du modèle. La changer demande une nouvelle calibration et, avec Docker, une image qui contient cette révision |
| `QUANTIFIE` | `1` | `0` sert la pleine précision ; demande aussi une nouvelle calibration |
| `CALIBRATION` | `service/calibration.json` | fichier de calibration. Le service refuse de démarrer s'il ne correspond pas au modèle |
| `MAX_LOT` | `64` | nombre maximal de phrases par lot |
| `API_URL` | `http://127.0.0.1:8000` | adresse du service, pour l'application web. `docker compose` la fixe à `http://api:8000` |

**Données et entraînement**

| Variable | Défaut | Rôle |
|---|---|---|
| `BASE_CSV` | `train.csv` | corpus de base de `donnees.melanger` |
| `TRAIN_CSV` | `train.csv` | fichier d'entraînement |
| `MAX_PAS` | `0` | nombre de pas ; à `0`, trois époques |
| `TAILLE_LOT`, `PAS_ACCUMULATION` | `16`, `2` | phrases par carte et pas d'accumulation. Multipliés par le nombre de cartes, ils donnent le lot effectif : 64 avec deux cartes |
| `GROUPER_LONGUEUR` | `0` | `1` regroupe les phrases de longueur proche, pour réduire le remplissage |
| `CONTINUER` | aucun | dossier de poids déjà affinés, à prolonger avec un optimiseur neuf |
| `TAUX` | `1e-4` | taux d'apprentissage, utilisé seulement avec `CONTINUER` |
| `GRAINE` | `42` | graine de l'entraînement ; avec `CONTINUER`, la valeur plus 1 est utilisée |
| `ESSAI_VITESSE` | `0` | nombre de pas d'un simple essai de vitesse, sans évaluation ni sauvegarde |
| `SORTIE_MODELE` | `byt5-arabizi` | dossier du modèle entraîné |
| `SORTIE_PREDICTIONS` | `byt5_predictions.csv` | prédictions sur le jeu de test |
| `PYTORCH_CUDA_ALLOC_CONF` | `expandable_segments:True` | réglage de la mémoire GPU de PyTorch, fixé par le script s'il est absent |

## Démarrage rapide

Pour lancer directement la chaîne complète, voir [Validation humaine](#validation-humaine). Les commandes suivantes reconstruisent le corpus et la baseline :

```bash
git clone https://github.com/SouleymaneDiallo04/ByT5-Arabizi-Normalizer
cd ByT5-Arabizi-Normalizer
python -m pip install -r requirements.txt

python -m donnees.extraction.extract_darija
python -m donnees.extraction.extract_doda
python -m donnees.extraction.extract_daa_pairs
python -m donnees.extraction.extract_doda_synthetic
python -m donnees.extraction.extract_doda_audio

python -m donnees.merge_all
python -m donnees.make_splits

python -m modele.baseline
python -m evaluation.evaluate
```

Les scripts lisent à distance uniquement les colonnes de texte des fichiers Parquet : il n'est pas nécessaire de télécharger les jeux de données complets (l'un d'eux pèse environ 475 Mo à cause de l'audio). Résultat : un fichier CSV par source, puis `darija_all.csv` pour le corpus fusionné.

> `extract_doda_audio` demande d'avoir accepté une fois les conditions du dépôt `atlasia/DODa-audio-dataset` sur sa page, puis d'être authentifié (`hf auth login`). `merge_all.py` signale les fichiers absents et poursuit avec les autres.

> Sous Windows, si le chemin utilisateur contient un espace, utiliser `python -m pip install ...` plutôt que `pip install ...`.

## Baseline et évaluation

La baseline est le plancher que le modèle doit dépasser. Elle n'apprend rien :
une table de correspondance de mots extraite du corpus d'entraînement, puis une
conversion caractère par caractère pour les mots qu'elle ignore.

| Système | CER | Exactitude phrase |
|---|---:|---:|
| Règles seules, aucune donnée | 0,2224 | 9,6 % |
| **Règles + table apprise sur le train** | **0,1735** | **18,2 %** |

Ces chiffres portent sur les 850 phrases du test. Sur les 678 phrases
d'évaluation, qui servent à comparer les modèles, la seconde baseline a un CER de
0,1699 et une exactitude de 17,6 %, contre 0,1033 et 32,2 % pour ByT5 (voir
[Résultats](#résultats)). L'écart mesure ce que le modèle apporte au-delà d'un
dictionnaire.

Les métriques sont produites par une **commande unique**, `evaluate.py`, qui
sert aussi au modèle et aux modèles publics de comparaison. Le détail des
résultats, par thème et par variété régionale, est dans la
[documentation](https://byt5-arabizi-normalizer.readthedocs.io/).

## Service

Le modèle est servi par une API REST documentée au format OpenAPI (EF-04).
Il est **quantifié en entier 8 bits**, ses 129 couches linéaires, et décode une
phrase à la fois : en lot, la sortie d'une phrase dépendrait de ses voisines. Sur
les 678 phrases d'évaluation, son CER est de 0,0935 contre 0,0915 en pleine
précision, pour un modèle de 302 Mo au lieu de 1 199 et une latence médiane deux
fois plus courte. Sans les « ? », ce petit écart de CER est établi (journal du
13 décembre). À travers l'API, sur le PC de démonstration, la latence médiane est
de 1,07 s par phrase, et le service occupe 1,1 Go de mémoire. `QUANTIFIE=0` sert
la pleine précision.

| Route | Rôle |
|---|---|
| `POST /normaliser` | une phrase : `{"texte": "chrit 3 tomobilat"}` |
| `POST /normaliser/lot` | de 1 à 64 phrases, résultats dans le même ordre (EF-06) |
| `GET /sante` | modèle, révision, variante (`int8` ou `fp32`) et appareil servis |
| `GET /docs` | page Swagger, pour appeler l'API depuis le navigateur |

### Avec Docker (ENF-01)

Seul Docker est nécessaire. Le modèle est téléchargé à la construction de
l'image, avec un jeton Hugging Face ayant accès à `sawti-nlp` ; le conteneur
démarre ensuite sans réseau ni jeton.

```bash
export HF_TOKEN=hf_...                     # PowerShell : $env:HF_TOKEN = "hf_..."
docker build --secret id=hf_token,env=HF_TOKEN -t byt5-arabizi .
docker run --rm -p 8000:8000 byt5-arabizi
```

**Lancé seul, ce conteneur n'enregistre pas les prédictions, qui échappent à la
validation humaine.** Cette commande ne sert qu'à un essai : pour la chaîne
complète, voir [Validation humaine](#validation-humaine).

Le jeton passe par un secret de construction : il ne reste dans aucune couche
de l'image. Une fois `docker ps` affichant `healthy`, la page Swagger est sur
<http://localhost:8000/docs>.

### Sans Docker

```bash
python -m pip install -r requirements-service.txt
uvicorn service.api:app --port 8000
```

Cette commande non plus n'enregistre rien tant que `DATABASE_URL` n'est pas définie.

Exemple d'appel, en Bash, quel que soit le mode de lancement :

```bash
curl -X POST http://localhost:8000/normaliser \
    -H "Content-Type: application/json" \
    -d '{"texte": "chrit 3 tomobilat"}'
```

Chaque résultat porte :

| Champ | Contenu |
|---|---|
| `id` | l'identifiant de la prédiction dans le registre de validation, ou `null` si le service n'enregistre pas (voir [Validation humaine](#validation-humaine)) |
| `sortie` | la transcription en écriture arabe |
| `confiance` | le **rang** de la confiance parmi les phrases du jeu de développement, en centièmes (PO-05). À 0,10, neuf phrases sur dix étaient plus sûres : les rangs bas désignent les sorties à faire relire |
| `confiance_brute` | la probabilité moyenne par octet produit, entre 0,92 et 1 en pratique, d'où le rang |
| `complete` | faux si la sortie a atteint la longueur maximale avant que le modèle termine la phrase |

Quelques règles, qui évitent des résultats faux sans signalement :

- **Une phrase ne dépasse pas 191 octets**, la longueur lue par le modèle à l'entraînement. Au-delà, le service répond 422 au lieu de tronquer l'entrée en silence.
- **Le modèle est figé à une révision du dépôt Hugging Face** (`service/config.py`), et le service refuse de démarrer si `service/calibration.json` a été calculé pour une autre révision ou une autre variante : la quantification déplace les confiances. `python -m service.calibrer` le recalcule (voir plus bas).
- **Transformers 5 est requis.** Le `config.json` publié ne se charge correctement qu'avec cette version ; voir le journal des décisions.
- Le dépôt Hugging Face est privé : définir `HF_TOKEN` avant de lancer le service.

La calibration se refait sur processeur, avec le torch de l'image, dans un
conteneur jetable : `pandas` et `scipy` n'y sont installés que le temps de la
commande, et le jeton Hugging Face local est monté en lecture seule pour lire
le jeu de développement, privé. Compter trois quarts d'heure pour 2 000 phrases.

```bash
docker compose build api
docker compose run --rm --no-deps -u root -e HF_HUB_OFFLINE=0 \
    -e HF_TOKEN_PATH=/run/jeton -v ~/.cache/huggingface/token:/run/jeton:ro \
    -v "$PWD:/app" --entrypoint sh api \
    -c "pip install -q pandas==2.3.3 scipy==1.18.1 && python -m service.calibrer"
docker compose build api                  # l'image embarque la nouvelle calibration
```

La robustesse du modèle servi à un arabizi bruité (majuscules, lettres
allongées, fautes, conventions d'un autre scripteur) se mesure de la même façon,
en une heure environ ; `--relire` relit ensuite `robustesse.csv` sans décoder :

```bash
docker compose run --rm --no-deps -u root -e HF_HUB_OFFLINE=0 \
    -e HF_TOKEN_PATH=/run/jeton -v ~/.cache/huggingface/token:/run/jeton:ro \
    -v "$PWD:/app" --entrypoint sh api \
    -c "pip install -q pandas==2.3.3 && python -m evaluation.robustesse_modele"
```

Les tests vérifient le contrat de l'API sans charger le modèle :

```bash
python -m pip install pytest httpx
python -m pytest
```

## Validation humaine

Toute prédiction passe par une validation humaine, qui alimente un registre
d'erreurs réutilisable pour le réentraînement. La conception est décrite dans
`docs/project/validation-humaine.md`. Trois conteneurs : le service, une base
Postgres et l'application web, qui sert à essayer le modèle et à valider ses
prédictions.

```bash
export HF_TOKEN=hf_...                     # pour construire l'image du service
docker compose up --build -d
```

| Adresse | Rôle |
|---|---|
| <http://localhost:8000/docs> | le service ; chaque réponse porte l'`id` de la prédiction enregistrée |
| <http://localhost:8001> | **l'application** : essayer une phrase ; sa transcription, sa confiance et un lien pour la valider |
| <http://localhost:8001/a-valider> | les prédictions à valider, les moins sûres d'abord |
| <http://localhost:8001/historique> | les décisions prises, chacune réouvrable |
| <http://localhost:8001/tableau-de-bord> | le registre en chiffres et le modèle servi |

L'application n'embarque pas le modèle : elle envoie chaque phrase au service,
qui l'enregistre dans le registre avant de répondre. Ses polices sont servies
localement, et elle fonctionne sans Internet.

Exporter les corrections pour l'entraînement (`--avec-confirmations` ajoute les
sorties confirmées). Les phrases du jeu de test sont retirées de l'export :

```bash
docker compose run --rm --no-deps -v "$PWD:/travail" -w /travail validation \
    python -m registre.exporter registre.csv --test test_real.csv
```

Sous PowerShell, écrire `"${PWD}:/travail"`. Sous Git Bash, préfixer la commande
par `MSYS_NO_PATHCONV=1`, sans quoi `/travail` est converti en chemin Windows.

Le registre survit à `docker compose down`. Il est effacé par
`docker compose down -v`.

Vérifier la chaîne complète, par exemple avant une démonstration : 21 contrôles
du service, de l'application, de l'export, des images et d'une panne de la base.
Le script écrit des prédictions de vérification : le lancer sur une pile d'essai.

```bash
docker compose -p byt5-essai up -d
python -m service.verifier_chaine --projet byt5-essai
```

## Documentation

La documentation complète est disponible sur Read the Docs : <https://byt5-arabizi-normalizer.readthedocs.io/>

Pour la construire en local :

```bash
python -m pip install -r docs/requirements.txt
python -m sphinx -b html docs docs/_build/html
```

## Limites connues

- Les conventions d'arabizi diffèrent selon les sources (la colonne `source` permet de les séparer).
- Les données synthétiques n'ont pas été relues exhaustivement par des locuteurs natifs.
- **Une seule référence par phrase.** Une autre écriture correcte compte comme une erreur, et certaines références de TerjamaBench portent des fautes volontaires (thème `incorrect_spellings`).
- **Un jeu de test limité.** Le CER, le WER et l'exactitude viennent de 678 phrases d'un seul jeu public, dont 40 mêlent darija et français.
- **Lots et int8.** En int8, la sortie d'une phrase peut dépendre des autres phrases de son lot : pour une même phrase, `/normaliser` et `/normaliser/lot` peuvent répondre différemment.
- **Modèle privé.** Les licences de certaines données d'entraînement, dont NileChat, ne permettent pas encore de décider s'il peut être publié.
- **Usage local.** L'interface de validation n'a pas d'authentification.

## Feuille de route

**Réalisé**

- [x] Corpus : extraction, fusion, nettoyage, jeu de test et découpage sans fuite
- [x] Baseline et évaluation reproductible
- [x] Entraînement de ByT5 et comparaison aux modèles publics
- [x] Service REST quantifié, confiance calibrée et Swagger
- [x] Validation humaine, registre d'erreurs et export pour le réentraînement
- [x] Diagrammes d'architecture et état de l'art

**En cours ou à faire**

- [ ] Améliorer le modèle : robustesse, cohérence des données et des écritures
- [ ] Rendre les sorties int8 indépendantes du lot, puis recalibrer la confiance
- [x] Client Python de l'API, testé avec le service et le registre ([page](docs/service/client.md))

**Pistes non réalisées**

- [ ] Lexique de mots français fréquents et phrases mixtes darija / français
- [ ] Nouveau Testament en darija (génération puis validation)

## Contributeurs

- **Souleymane Diallo**
- **Hinimdou Morsia Guitdam**

## Licence

Le corpus fusionné suit la licence la plus restrictive de ses sources, **CC BY-NC 4.0** (usage non commercial). Consulter la licence de chaque jeu de données d'origine avant toute réutilisation. La licence du code reste à définir.

## Remerciements

Ce travail repose sur les jeux de données publiés par `DrIAmed`, `MBZUAI-Paris`, `OiQ` et `Haitam03` sur Hugging Face.
