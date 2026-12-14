"""Appels de l'application au service du modele (service/api.py).

L'application n'embarque pas le modele : elle le demande au service, qui
enregistre chaque prediction dans le registre avant de repondre. Une phrase
essayee ici attend donc une validation humaine, comme toute autre.

Bibliotheque standard seulement, pour garder l'image de l'application legere.
"""

import json
import urllib.error
import urllib.request

DELAI = 120          # une phrase en int8 prend moins d'une seconde ; marge pour le demarrage
DELAI_SANTE = 2      # l'en-tete de chaque page ne doit pas attendre un service absent


class ErreurService(RuntimeError):
    """Le service n'a pas rendu de prediction ; le message s'adresse a l'utilisateur."""

    def __init__(self, message, code):
        """Garde le message et le code HTTP a renvoyer a l'utilisateur."""
        super().__init__(message)
        self.code = code


def detail(corps):
    """Le message d'erreur d'une reponse de FastAPI, lisible par un humain."""
    try:
        d = json.loads(corps)["detail"]
    except (ValueError, KeyError, TypeError):
        return corps.strip()[:300]
    if isinstance(d, list):
        return " ".join(str(x.get("msg", x)).removeprefix("Value error, ") for x in d)
    return str(d)


def appeler(url, chemin, corps=None, delai=DELAI):
    """Requete JSON au service.

    Raises:
        ErreurService: refus du service (4xx, 503) ou service injoignable (502).
    """
    donnees = None if corps is None else json.dumps(corps).encode("utf-8")
    requete = urllib.request.Request(url.rstrip("/") + chemin, data=donnees,
                                     headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(requete, timeout=delai) as reponse:
            return json.loads(reponse.read().decode("utf-8"))
    except urllib.error.HTTPError as erreur:
        raise ErreurService(detail(erreur.read().decode("utf-8", "replace")),
                            erreur.code) from erreur
    except (urllib.error.URLError, TimeoutError, OSError) as erreur:
        raise ErreurService("Le service du modèle ne répond pas. Vérifier qu'il est "
                            "démarré.", 502) from erreur


def normaliser(url, texte, delai=DELAI):
    """Normalise une phrase ; rend le resultat du service, id du registre compris."""
    return appeler(url, "/normaliser", {"texte": texte}, delai)


def sante(url, delai=DELAI_SANTE):
    """Etat du service : modele, revision, variante, registre."""
    return appeler(url, "/sante", delai=delai)
