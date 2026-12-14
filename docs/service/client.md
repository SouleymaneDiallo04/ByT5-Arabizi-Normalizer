# Appeler le service depuis une application

{doc}`L'API <api>` reçoit des phrases d'au plus 191 octets, par lots d'au plus 64.
Une application a plutôt des textes entiers à traiter. Le client Python
`service/client.py` fait le lien, sans nouvelle dépendance : il n'utilise que la
bibliothèque standard.

## Ce que fait le client

```{mermaid}
sequenceDiagram
    participant App as Application
    participant C as service.client
    participant A as API du normaliseur
    participant R as Registre (PostgreSQL)
    participant V as Interface de validation
    App->>C: textes entiers
    C->>C: découpe en phrases de 191 octets au plus
    loop lots de 64 phrases au plus
        C->>A: POST /normaliser/lot
        A->>R: enregistre chaque prédiction
        A-->>C: sortie, confiance, id, complete
    end
    C-->>App: un résultat par texte, avec les id du registre
    V->>R: un humain confirme, corrige ou écarte
```

```python
from service.client import ClientNormaliseur, RegistreIndisponible

client = ClientNormaliseur("http://localhost:8000")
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

Le client découpe chaque texte aux fins de phrase, puis entre les mots si une
phrase reste trop longue. Il ne coupe jamais un mot : un mot de plus de 191 octets
est refusé.

## Quand le client s'arrête

| situation | réponse du service | comportement du client |
|---|---|---|
| registre injoignable | 503 | `RegistreIndisponible` : **rien n'est rendu** |
| service sans registre | `/sante` répond `registre: false` | `RegistreIndisponible`, sauf `exiger_registre=False` |
| phrase vide ou trop longue | 422 | `ValueError`, avec le message du service |
| service trop lent | délai dépassé | exception réseau de `urllib` |

Une prédiction qui ne serait pas enregistrée échapperait à la validation humaine
exigée par les directives du projet. Le client s'arrête donc plutôt que de la
rendre. C'est à l'application de décider si elle réessaie plus tard.

**Durée d'un lot.** En int8, le service décode une phrase à la fois, pour que la
sortie d'une phrase ne dépende pas des autres. La latence médiane de `questions`
est d'environ 0,5 s par phrase, mesurée sur 2 cœurs pour les phrases du réglage
({doc}`journal <../project/decisions>`, 13 décembre). Un lot de 64 phrases peut
donc dépasser une demi-minute. Le délai du client est de 300 s par défaut.

## Tests

`tests/test_client.py` vérifie le découpage, l'ordre des résultats, la taille
des lots et les arrêts, avec une fausse API HTTP. Un dernier test lance la vraie
application FastAPI avec un registre SQLite : chaque phrase envoyée par le client
y est enregistrée et attend sa validation.
