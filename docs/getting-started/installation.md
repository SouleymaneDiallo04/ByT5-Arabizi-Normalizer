# Installation

Pour lancer seulement le service, sa base et l'interface de validation, Docker
suffit : suivre la page {doc}`../service/api`.

Pour travailler sur les données, l'évaluation ou l'entraînement, il faut Git et
Python 3.13, la version utilisée pour les tests et les images.

```bash
git clone https://github.com/SouleymaneDiallo04/ByT5-Arabizi-Normalizer
cd ByT5-Arabizi-Normalizer
```

## Dépendances

Chaque usage a son propre fichier de dépendances :

| Usage | Fichier |
|---|---|
| Données et évaluation | `requirements.txt` |
| Entraînement, sur GPU | `requirements-train.txt` |
| Service, sans Docker | `requirements-service.txt` |
| Interface de validation, sans Docker | `requirements-validation.txt` |
| Cette documentation | `docs/requirements.txt` |

Par exemple, pour les données et l'évaluation :

```bash
python -m pip install -r requirements.txt
```

```{tip}
Sous Windows, si le chemin utilisateur contient un espace, `pip install` peut
échouer avec « Unable to create process ». Utilisez `python -m pip install`.
```

Certains jeux de données exigent d'accepter leurs conditions sur Hugging Face, puis
de se connecter avec `hf auth login`.

## Construire la documentation

Installez ses dépendances dans un environnement séparé, car ses versions sont
fixées :

```bash
python -m pip install -r docs/requirements.txt
python -m sphinx -W -b html docs docs/_build/html
```

Ouvrez ensuite `docs/_build/html/index.html` dans un navigateur. Les équations et
les diagrammes demandent une connexion Internet.
