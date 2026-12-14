# Architecture

Cette page répond à la directive du cadrage sur les diagrammes d'architecture :
elle montre les flux entre l'interface, le service, la base de données et le
modèle. Les trois premiers diagrammes suivent les niveaux du modèle C4
(contexte, conteneurs, composants), du plus général au plus détaillé. Tous sont
en Mermaid et décrivent le code du dépôt.

**Conventions.** Un trait plein est un échange automatique. Un trait en
pointillés est une étape lancée à la main, ou prévue mais pas encore réalisée :
son étiquette le précise.

## Niveau 1 : contexte

Qui utilise le système, et de quoi il dépend.

```{mermaid}
flowchart LR
    client["<b>Client de l'API</b><br/>script ou page Swagger"]:::personne
    validateur["<b>Validateur</b><br/>confirme, corrige ou écarte"]:::personne
    equipe["<b>Équipe du projet</b><br/>données, entraînement, publication"]:::personne

    systeme["<b>ByT5-Arabizi Normalizer</b><br/>arabizi vers darija en écriture<br/>arabe, chaque prédiction<br/>soumise à validation"]:::systeme

    sawti["<b>Plateforme Sawti</b><br/>chaîne d'ingestion"]:::externe
    hf["<b>Hugging Face</b><br/>modèle et corpus, dépôts privés"]:::externe
    kaggle["<b>Kaggle</b><br/>entraînement sur GPU"]:::externe

    client -->|"phrases (HTTP, JSON)"| systeme
    validateur -->|"décisions (navigateur)"| systeme
    sawti -.->|"prévu, pas réalisé"| systeme
    equipe -.->|"exporte les corrections"| systeme
    systeme -->|"télécharge le modèle à la<br/>construction de l'image"| hf
    equipe -.->|"publie modèle et corpus"| hf
    equipe -.->|"lance l'entraînement"| kaggle

    classDef personne fill:#08427b,stroke:#052e56,color:#ffffff
    classDef systeme fill:#1168bd,stroke:#0b4884,color:#ffffff
    classDef externe fill:#6b6b6b,stroke:#4a4a4a,color:#ffffff
```

Le service s'appelle par de simples requêtes HTTP, sans code propre à un client :
voir « Le contrat de l'API », plus bas, et le {doc}`client Python <../service/client>`.

## Niveau 2 : conteneurs

Les trois conteneurs de `compose.yaml`, chacun avec un seul rôle. Les ports ne
sont ouverts que sur la machine locale, car l'interface n'a pas
d'authentification. Celui de la base n'est pas publié.

```{mermaid}
flowchart TB
    client["<b>Client de l'API</b>"]:::personne
    validateur["<b>Validateur</b>"]:::personne
    hf["<b>Hugging Face</b><br/>modèle, dépôt privé"]:::externe

    subgraph compose["docker compose"]
        api["<b>api</b> : service de normalisation<br/>FastAPI, PyTorch sur processeur<br/>127.0.0.1:8000"]:::conteneur
        validation["<b>validation</b> : application web<br/>essayer, valider, tableau de bord<br/>FastAPI, sans le modèle<br/>127.0.0.1:8001"]:::conteneur
        base[("<b>base</b> : registre de validation<br/>PostgreSQL 17<br/>port non publié")]:::base
        volume[/"volume <b>registre</b>"/]:::base
    end

    client -->|"POST /normaliser, /normaliser/lot"| api
    validateur -->|"pages HTML et formulaires"| validation
    api -->|"enregistre chaque prédiction<br/>avant de répondre (SQL)"| base
    validation -->|"lit les prédictions,<br/>enregistre les décisions (SQL)"| base
    validation -->|"phrase essayée :<br/>POST /normaliser"| api
    base --- volume
    hf -->|"construction de l'image, jeton passé<br/>en secret et absent de l'image"| api

    classDef personne fill:#08427b,stroke:#052e56,color:#ffffff
    classDef conteneur fill:#1f6fb5,stroke:#0b4884,color:#ffffff
    classDef base fill:#2f7d4f,stroke:#1d5334,color:#ffffff
    classDef externe fill:#6b6b6b,stroke:#4a4a4a,color:#ffffff
```

Au démarrage, `api` attend que `base` soit prête, puis crée les tables.
`validation` attend `api`, pour que les deux ne les créent pas en même temps.
Une fois construite, l'image `api` n'a plus besoin du réseau pour charger le
modèle (`HF_HUB_OFFLINE=1`). Le volume garde les données après
`docker compose down`, mais `docker compose down -v` les efface.

## Niveau 3 : composants

Les modules Python des deux conteneurs applicatifs. `registre/`, en violet, est
copié dans les deux images : le service et l'interface utilisent le même schéma.

**Conteneur `api`**

```{mermaid}
flowchart TB
    routes["<b>service/api.py</b><br/>routes et schémas ; refuse les textes<br/>vides ou de plus de 191 octets"]:::composant
    norm["<b>service/normaliseur.py</b><br/>nettoyage, modèle chargé une fois,<br/>une requête à la fois"]:::composant
    calib["<b>service/calibration.py</b><br/>rang de la confiance, de 0 à 1"]:::composant
    reg["<b>registre/depot.py</b><br/>accès à la base"]:::commun
    inf["<b>modele/inference.py</b><br/>décodage, confiance brute"]:::composant
    quant["<b>modele/quantification.py</b><br/>int8 au démarrage, si QUANTIFIE=1"]:::composant
    json[/"service/calibration.json"/]:::fichier
    base[("base")]:::base

    routes -->|"textes"| norm
    routes -->|"confiance brute"| calib
    routes -->|"prédictions"| reg
    norm --> inf
    norm --> quant
    calib --> json
    reg --> base

    classDef composant fill:#1f6fb5,stroke:#0b4884,color:#ffffff
    classDef commun fill:#6a4a96,stroke:#4e3570,color:#ffffff
    classDef base fill:#2f7d4f,stroke:#1d5334,color:#ffffff
    classDef fichier fill:#f2f2f2,stroke:#6b6b6b,color:#1a1a1a
```

**Conteneur `validation`**, sans PyTorch ni modèle

```{mermaid}
flowchart TB
    app["<b>validation/app.py</b><br/>routes et contrôle des décisions"]:::composant
    html["<b>validation/gabarits/</b><br/>pages HTML"]:::composant
    norm["<b>donnees/normalisation.py</b><br/>refus des corrections vocalisées"]:::composant
    reg["<b>registre/depot.py</b><br/>accès à la base"]:::commun
    base[("base")]:::base

    app --> html
    app --> norm
    app -->|"lecture et décisions"| reg
    reg --> base

    classDef composant fill:#1f6fb5,stroke:#0b4884,color:#ffffff
    classDef commun fill:#6a4a96,stroke:#4e3570,color:#ffffff
    classDef base fill:#2f7d4f,stroke:#1d5334,color:#ffffff
```

**Le service refuse de démarrer** si `calibration.json` a été calculé pour un
autre modèle, une autre révision ou une autre variante (`int8` ou `fp32`). Les
confiances affichées seraient fausses sans que rien ne le signale.

## Le parcours d'une prédiction

Le service enregistre la prédiction **avant** de répondre. Si le registre ne
répond pas, il renvoie 503 et aucune prédiction, car elle échapperait à la
validation humaine.

```{mermaid}
sequenceDiagram
    actor C as Client
    participant A as service/api.py
    participant N as Normaliseur (ByT5)
    participant K as Calibration
    participant R as Registre (PostgreSQL)

    C->>A: POST /normaliser {"texte": "chrit 3 tomobilat"}
    alt texte vide ou de plus de 191 octets
        A-->>C: 422, avec le motif
    else texte accepté
        A->>A: nettoyer (NFKC, espaces)
        A->>N: normaliser
        N-->>A: sortie, confiance brute, complete
        A->>K: rang(confiance brute)
        K-->>A: confiance entre 0 et 1
        A->>R: enregistrer, statut a_valider
        alt registre injoignable
            R--xA: erreur de connexion
            A-->>C: 503, sans prédiction
        else prédiction enregistrée
            R-->>A: id
            A-->>C: 200 {id, entree, sortie, confiance, confiance_brute, complete}
        end
    end
```

`/normaliser/lot` suit le même parcours, avec 64 phrases au plus par défaut
(`MAX_LOT`). Si l'une est refusée, tout le lot l'est. Sans `DATABASE_URL`, le
service tourne sans registre et renvoie `id: null` : **ce mode, pratique pour un
essai, ne respecte pas la directive de validation humaine**. `docker compose`
active toujours le registre.

## La validation humaine

Les prédictions les moins sûres passent en premier. La confiance ne sert qu'à
les ordonner : elle n'en dispense aucune.

```{mermaid}
sequenceDiagram
    actor V as Validateur
    participant W as validation/app.py
    participant R as Registre (PostgreSQL)

    V->>W: GET /suivante
    W->>R: prédiction en attente la moins sûre
    R-->>W: id
    W-->>V: redirection vers /prediction/{id}
    V->>W: POST décision, texte, motif, nom
    W->>W: vérifier que le texte correspond à la décision
    alt saisie incohérente
        W-->>V: 422 et message, rien n'est enregistré
    else saisie valable
        W->>R: ajoute la décision et met à jour le statut<br/>(une seule transaction)
        W-->>V: prédiction suivante, ou retour à l'historique
    end
```

Une décision n'est jamais effacée. Revenir sur une phrase en ajoute une nouvelle,
et la plus récente fait foi. Toute décision peut être remplacée par une autre,
depuis l'historique :

```{mermaid}
stateDiagram-v2
    [*] --> a_valider : prédiction enregistrée
    state "décision prise, révisable" as prise {
        confirmee : confirmee (sortie juste)
        corrigee : corrigee (texte corrigé)
        ecartee : ecartee (phrase inutilisable)
    }
    a_valider --> confirmee
    a_valider --> corrigee
    a_valider --> ecartee
```

## Les données du registre

```{mermaid}
erDiagram
    PREDICTIONS ||--o{ VALIDATIONS : "reçoit"
    PREDICTIONS {
        int id PK
        datetime cree_le
        text entree "texte reçu, tel quel"
        text entree_propre "texte lu par le modèle"
        text sortie
        float confiance "rang, de 0 à 1"
        float confiance_brute
        bool complete "faux si la sortie est tronquée"
        text revision "sha:variante du modèle"
        string statut "indexé avec confiance"
    }
    VALIDATIONS {
        int id PK
        int prediction_id FK
        datetime cree_le
        string decision "confirmee, corrigee ou ecartee"
        text correction "si corrigee"
        string motif "si ecartee"
        text validateur
        text remarque
    }
```

La vue SQL `registre_erreurs` contient chaque prédiction actuellement corrigée,
avec sa dernière correction. **C'est le registre d'erreurs demandé par la
directive**. Il se met à jour dès qu'une décision est prise, car il est calculé
à partir des deux tables.

## La boucle de réentraînement

Les décisions rejoignent le registre automatiquement. Le réentraînement, lui, se
lance à la main : il demande un GPU, et un nouveau modèle ne remplace l'ancien
qu'après une évaluation.

```{mermaid}
flowchart LR
    subgraph auto["1. automatique"]
        direction TB
        api["api"]:::conteneur -->|"prédictions"| base[("registre")]:::base
        validation["validation"]:::conteneur -->|"décisions"| base
    end
    subgraph donnees["2. données, à la main"]
        direction TB
        export["<b>registre.exporter</b><br/>retire les phrases<br/>du test"]:::etape
        ajout["<b>donnees.ajouter_source</b><br/>retire test, dev<br/>et doublons"]:::etape
        melange["<b>donnees.melanger</b><br/>corpus et NileChat,<br/>proportion fixée"]:::etape
        export -.-> ajout -.-> melange
    end
    subgraph modele["3. modèle, à la main"]
        direction TB
        train["<b>modele.train_byt5</b><br/>GPU Kaggle"]:::etape
        eval["<b>evaluation</b><br/>CER, WER, exactitude"]:::etape
        publi["publication d'une<br/>révision du modèle"]:::etape
        calibrer["service/config.py,<br/>puis <b>service.calibrer</b>"]:::etape
        image["nouvelle image api :<br/>retour à l'étape 1"]:::etape
        train -.-> eval
        eval -.->|"si retenu"| publi
        publi -.-> calibrer -.-> image
    end

    auto -.->|"registre"| donnees
    donnees -.->|"corpus"| modele

    classDef conteneur fill:#1f6fb5,stroke:#0b4884,color:#ffffff
    classDef base fill:#2f7d4f,stroke:#1d5334,color:#ffffff
    classDef etape fill:#fff4d6,stroke:#9a6b00,color:#1a1a1a
```

**Le jeu de test est protégé deux fois** : `registre.exporter` et
`donnees.ajouter_source` retirent toute phrase dont l'arabizi ou l'arabe y
figure. Sans cela, une phrase du test envoyée au service puis corrigée pourrait
servir à l'entraînement et fausser l'évaluation. `tests/test_boucle.py` vérifie
le parcours jusqu'au fichier d'entraînement, sans réseau ni GPU.

Depuis la racine du dépôt, en Bash, avec la chaîne démarrée et `test_real.csv`
dans le dossier courant :

```bash
# 1. Exporter les corrections, et les confirmations comme exemples justes
docker compose run --rm --no-deps -v "$PWD:/travail" -w /travail validation \
    python -m registre.exporter registre.csv --test test_real.csv --avec-confirmations

# 2. Les ajouter au corpus, sans toucher au dev ni au test
python -m donnees.ajouter_source registre.csv train_registre.csv

# 3. Préparer le mélange : 58,4 % de corpus, 15 000 pas, comme le mélange 3
BASE_CSV=train_registre.csv python -m donnees.melanger nilechat_translit.csv 0.584 15000

# 4. Entraîner sur GPU, puis évaluer
TRAIN_CSV=train_melange.csv MAX_PAS=15000 SORTIE_PREDICTIONS=byt5_registre.csv \
    python -m modele.train_byt5
python -m evaluation.evaluate byt5_registre.csv
```

NileChat est privé : il faut un accès à `sawti-nlp/nilechat-arabizi-pairs`. Le
README détaille l'export sous Windows, les variables d'environnement et la
calibration.

## Le contrat de l'API

Le service suit la norme OpenAPI. La page Swagger est sur `/docs`, et le schéma
lisible par une machine sur `/openapi.json`. Un client peut en tirer son code
d'appel.

| Code | Signification | Réaction conseillée |
|---|---|---|
| 200 | prédiction rendue, et enregistrée si le registre est actif | l'utiliser en tenant compte de `complete`, et garder l'`id` pour suivre sa validation |
| 422 | requête invalide : texte vide, trop long, ou lot hors limites | corriger la requête ; découper un texte de plus de 191 octets en phrases |
| 503 | registre injoignable, aucune prédiction rendue | réessayer plus tard |

`confiance` est un rang parmi les phrases du jeu de développement, pas une
probabilité que la phrase soit juste. Un texte de plus de 191 octets est refusé,
et non coupé, pour ne pas en perdre une partie en silence.

## Limites

- L'interface n'a pas d'authentification : l'ensemble est prévu pour une
  utilisation locale.
- L'API ne permet pas encore de connaître la décision prise pour un `id`.
- Le service traite une requête à la fois, car une seule phrase occupe déjà
  tout le processeur.
- Le réentraînement n'est pas déclenché automatiquement.
