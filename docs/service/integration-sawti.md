# Intégration à Sawti

Le cahier des charges demande que le normaliseur s'intègre « comme étape de
prétraitement NLP dans la chaîne d'ingestion de la plateforme ». Cette page
décrit comment le brancher. Elle décrit aussi ce qui n'a pas pu être fait.

```{important}
**Cette intégration n'a pas été essayée dans Sawti** : le code de la plateforme
n'était pas disponible. Ce qui est livré et testé, c'est le client Python et son
fonctionnement avec l'API réelle et un registre de validation.
```

## Où se place le normaliseur

Un texte en arabizi entre dans Sawti, par exemple une transcription ou un
message. Avant de le stocker ou de le passer aux modèles suivants, la chaîne
d'ingestion le confie au normaliseur. Chaque phrase normalisée est enregistrée
dans le registre et attend une validation humaine. Les corrections alimentent
ensuite le réentraînement.

```{mermaid}
sequenceDiagram
    participant S as Chaîne d'ingestion de Sawti
    participant C as service.client
    participant A as API du normaliseur
    participant R as Registre (PostgreSQL)
    participant V as Interface de validation
    S->>C: textes entiers
    C->>C: découpe en phrases de 191 octets au plus
    loop lots de 64 phrases au plus
        C->>A: POST /normaliser/lot
        A->>R: enregistre chaque prédiction
        A-->>C: sortie, confiance, id, complete
    end
    C-->>S: un résultat par texte, avec les id du registre
    V->>R: un humain confirme, corrige ou écarte
    R-->>S: export pour le réentraînement
```

## Le client

`service/client.py` s'ajoute à une application Python sans nouvelle dépendance.

```python
from service.client import ClientNormaliseur, RegistreIndisponible

client = ClientNormaliseur("http://api:8000")
client.sante()                       # refuse un service sans registre
for r in client.normaliser(["chrit 3 tomobilat", "wach nta labas? kanbghik bzaf."]):
    print(r["sortie"], r["confiance"], r["ids"], r["complete"])
```

Chaque résultat porte :

| champ | contenu |
|---|---|
| `entree` | le texte reçu, tel quel |
| `sortie` | sa transcription, phrases rejointes par une espace |
| `ids` | l'identifiant de chaque phrase dans le registre |
| `confiances` | le rang de confiance de chaque phrase, entre 0 et 1 |
| `confiance` | le plus bas de ces rangs : la phrase la moins sûre fixe celui du texte |
| `complete` | faux si une phrase a atteint la longueur maximale sans être terminée |

Le service lit au plus 191 octets par phrase. Le client découpe donc chaque texte
aux fins de phrase, puis entre les mots si une phrase reste trop longue. Il ne
coupe jamais un mot : un mot de plus de 191 octets est refusé.

## Ce qui arrête l'ingestion

| situation | réponse du service | comportement du client |
|---|---|---|
| registre injoignable | 503 | `RegistreIndisponible` : **rien n'est rendu** |
| service sans registre | `/sante` répond `registre: false` | `RegistreIndisponible`, sauf `exiger_registre=False` |
| phrase vide ou trop longue | 422 | `ValueError`, avec le message du service |
| service lent | délai dépassé | exception réseau de `urllib` |

Une prédiction qui ne serait pas enregistrée échapperait à la validation
humaine exigée par les directives. Le client s'arrête donc plutôt que de la
rendre. C'est à la chaîne d'ingestion de décider si elle réessaie plus tard ou
si elle met le texte de côté.

## Déploiement à côté de Sawti

Les trois conteneurs de `compose.yaml` (`api`, `base`, `validation`) restent
isolés. Pour que Sawti les appelle, deux options :

- **Même machine** : relier les deux projets à un réseau Docker commun, puis
  appeler `http://api:8000` depuis Sawti.
- **Machines différentes** : exposer le port de l'API derrière le proxy de Sawti.
  L'interface de validation n'a pas d'authentification : elle ne doit pas être
  exposée sur un réseau ouvert sans en ajouter une.

**Débit.** En int8, le service décode une phrase à la fois, pour que la sortie ne
dépende pas des autres phrases du lot. La latence médiane de `questions` est
d'environ 0,5 s par phrase sur 2 cœurs, mesurée sur le réglage
({doc}`journal <../project/decisions>`, 13 décembre). Un lot de 64 phrases peut
donc prendre plus d'une demi-minute. Le délai du client est de 300 s par défaut.

## Ce qui reste à faire avec l'équipe de Sawti

1. Choisir le point d'appel dans la chaîne d'ingestion, et le format des textes
   transmis.
2. Décider du sort d'un texte quand le registre est indisponible : nouvel essai,
   file d'attente ou mise de côté.
3. Relier les `ids` du registre aux enregistrements de Sawti, pour reporter les
   corrections humaines dans ses données.
4. Ajouter une authentification à l'interface de validation, si elle doit être
   accessible hors de la machine.
5. Faire un essai de bout en bout dans Sawti, puis mesurer la latence réelle.
