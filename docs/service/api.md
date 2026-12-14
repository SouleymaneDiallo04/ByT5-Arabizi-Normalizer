# API REST

Le service reçoit de l'arabizi et renvoie la même phrase en écriture arabe, avec
une confiance entre 0 et 1. L'API suit la norme OpenAPI. Une fois le service lancé,
sa page Swagger, sur <http://localhost:8000/docs>, permet d'essayer chaque route.

## Lancer le service

Cette commande lance le service, sa base de données et l'application web, qui sert
à essayer le modèle et à valider ses prédictions sur <http://localhost:8001>.
Elle demande Docker et un jeton Hugging Face qui a accès au modèle privé. Le README
détaille les prérequis et les variables d'environnement. Changez le mot de passe de
la base (`REGISTRE_MOT_DE_PASSE`) avant le premier lancement, sauf pour un simple
essai local.

`````{tab-set}
:sync-group: terminal

````{tab-item} Bash
:sync: bash

```bash
export HF_TOKEN=hf_...
docker compose up --build -d
```
````

````{tab-item} PowerShell
:sync: powershell

```powershell
$env:HF_TOKEN = "hf_..."
docker compose up --build -d
```
````
`````

Le jeton sert seulement à construire l'image, où il n'est pas conservé. Le service
est prêt quand `docker compose ps` affiche `healthy` pour `api`.

```{warning}
Lancé sans base (`DATABASE_URL` absente), le service répond mais n'enregistre
rien : les prédictions échappent à la validation humaine. `GET /sante` renvoie
alors `"registre": false`.
```

## Les routes

| Route | Rôle |
|---|---|
| `POST /normaliser` | normalise une phrase |
| `POST /normaliser/lot` | normalise de 1 à 64 phrases (limite par défaut), en gardant leur ordre |
| `GET /sante` | indique le modèle servi, sa révision et si un registre est configuré |

### Normaliser une phrase

`````{tab-set}
:sync-group: terminal

````{tab-item} Bash
:sync: bash

```bash
curl -X POST http://localhost:8000/normaliser \
    -H "Content-Type: application/json" \
    -d '{"texte": "chrit 3 tomobilat"}'
```
````

````{tab-item} PowerShell
:sync: powershell

```powershell
Invoke-RestMethod -Method Post -Uri http://localhost:8000/normaliser `
    -ContentType "application/json; charset=utf-8" `
    -Body '{"texte": "chrit 3 tomobilat"}'
```
````

````{tab-item} Python
:sync: python

```python
import requests

reponse = requests.post(
    "http://localhost:8000/normaliser",
    json={"texte": "chrit 3 tomobilat"},
    timeout=60,
)
reponse.raise_for_status()
print(reponse.json()["sortie"])
```
````
`````

Pour cet exemple, le modèle renvoie `شريت 3 طوموبيلات`. La réponse contient :

| Champ | Contenu |
|---|---|
| `id` | identifiant de la prédiction à valider, ou `null` sans registre |
| `entree` | texte reçu, tel quel |
| `sortie` | transcription en écriture arabe |
| `confiance` | rang parmi les phrases de développement, de 0 à 1. **Ce n'est pas une probabilité que la sortie soit juste** |
| `confiance_brute` | moyenne géométrique des probabilités des jetons produits |
| `complete` | `false` si la sortie a été coupée à la longueur maximale |

{doc}`L'article <../article>` définit la confiance et montre ce qu'elle permet.

### Normaliser un lot

```json
{"textes": ["chrit 3 tomobilat", "kanbghik bzaf"]}
```

La réponse contient une liste `resultats`, dans l'ordre de la requête. Si une
phrase est invalide, tout le lot est refusé, et le message indique laquelle. Sur
processeur, un lot n'est pas beaucoup plus rapide que des requêtes séparées.

## Les erreurs

| Code | Cause | Que faire |
|---|---|---|
| `422` | phrase vide ou de plus de 191 octets, lot vide ou trop grand, format invalide | corriger la requête, ou découper un texte long en phrases |
| `503` | registre configuré, mais injoignable | vérifier la base, puis réessayer |

Une phrase trop longue est refusée, pour ne pas être coupée sans prévenir. Si le
registre est injoignable, la prédiction n'est pas renvoyée, car elle échapperait à
la validation. Une erreur `503` peut prendre plusieurs secondes.

## Garanties et limites

- **Version du modèle.** Le service fixe la révision exacte et la renvoie dans
  `GET /sante`. Il refuse de démarrer si la calibration vient d'une autre révision
  ou d'une autre variante.
- **Enregistrement.** Avec un registre, le service enregistre chaque prédiction
  avant de la renvoyer ({doc}`validation humaine <../project/validation-humaine>`).
- **Lots en int8.** Le service décode chaque phrase seule : la sortie d'une phrase
  ne dépend pas des autres phrases du lot.
- **Sécurité.** L'API n'a pas d'authentification : ne l'exposez pas directement
  sur Internet.
- **Latence.** Lors de l'essai du 14 décembre, à travers l'API, la médiane était de
  1,07 s par phrase sur un PC portable, et le 90ᵉ percentile de 1,58 s. Elle dépend
  de la machine et de la longueur de la phrase. La première requête peut être plus
  lente.
- **Vérification.** `python -m service.verifier_chaine --projet byt5-essai`
  contrôle la chaîne complète en 21 points, sur une pile d'essai.
