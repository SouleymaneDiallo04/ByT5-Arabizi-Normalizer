"""Client de l'API, pour une chaine d'ingestion comme celle de Sawti.

Le service attend des phrases d'au plus 191 octets, par lots d'au plus 64.
Une chaine d'ingestion recoit plutot des textes entiers. Ce client :

  - decoupe chaque texte en phrases, aux fins de phrase puis entre les mots ;
  - envoie les phrases par lots, et rend un resultat par texte, dans l'ordre ;
  - garde l'identifiant de chaque phrase dans le registre de validation ;
  - s'arrete si le registre est injoignable (503), ou s'il n'est pas configure :
    une prediction qui n'y serait pas enregistree echapperait a la validation
    humaine exigee par le cahier des charges.

Bibliotheque standard seulement : il s'ajoute a une application existante sans
nouvelle dependance. Il n'a pas ete essaye dans Sawti, dont le code n'etait pas
disponible (docs/service/integration-sawti.md).

Exemple :
    from service.client import ClientNormaliseur
    client = ClientNormaliseur("http://api:8000")
    client.sante()
    for r in client.normaliser(["chrit 3 tomobilat", "wach nta labas?"]):
        print(r["sortie"], r["confiance"], r["ids"])
"""

import json
import re
import urllib.error
import urllib.request

MAX_OCTETS = 191
TAILLE_LOT = 64
FIN_PHRASE = re.compile(r"(?<=[.!?؟…])\s+")


class RegistreIndisponible(RuntimeError):
    """Le registre de validation ne peut pas recevoir les predictions."""


def octets(texte):
    """Longueur d'un texte en octets UTF-8, celle que lit le modele."""
    return len(texte.encode("utf-8"))


def decouper(texte, max_octets=MAX_OCTETS):
    """Decoupe un texte en morceaux d'au plus max_octets, sans couper de mot.

    Les fins de phrase servent d'abord de limites, puis les espaces. Les
    morceaux, rejoints par une espace, redonnent les mots du texte dans l'ordre.

    Raises:
        ValueError: un mot seul depasse max_octets.
    """
    morceaux = []
    for phrase in FIN_PHRASE.split(" ".join(texte.split())):
        if not phrase:
            continue
        courant = ""
        for mot in phrase.split(" "):
            if octets(mot) > max_octets:
                raise ValueError(f"mot de plus de {max_octets} octets : {mot[:30]}...")
            essai = f"{courant} {mot}" if courant else mot
            if octets(essai) > max_octets:
                morceaux.append(courant)
                essai = mot
            courant = essai
        morceaux.append(courant)
    return morceaux


class ClientNormaliseur:
    """Appelle /sante et /normaliser/lot d'une instance du service."""

    def __init__(self, url, delai=300, taille_lot=TAILLE_LOT, exiger_registre=True):
        """Prepare le client.

        Args:
            url: adresse du service, par exemple http://api:8000.
            delai: secondes accordees a une requete ; un lot de 64 phrases en
                int8, decodees une a une, peut prendre une minute.
            taille_lot: phrases par requete, au plus 64.
            exiger_registre: refuse un service dont les predictions ne passent
                pas par la validation humaine.
        """
        self.url = url.rstrip("/")
        self.delai = delai
        self.taille_lot = min(taille_lot, TAILLE_LOT)
        self.exiger_registre = exiger_registre

    def _appeler(self, chemin, corps=None):
        """Requete HTTP, corps et reponse en JSON.

        Raises:
            RegistreIndisponible: le service repond 503.
            ValueError: le service refuse la requete (4xx), avec son message.
        """
        donnees = None if corps is None else json.dumps(corps).encode("utf-8")
        requete = urllib.request.Request(self.url + chemin, data=donnees,
                                         headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(requete, timeout=self.delai) as reponse:
                return json.loads(reponse.read().decode("utf-8"))
        except urllib.error.HTTPError as erreur:
            detail = erreur.read().decode("utf-8", "replace")
            if erreur.code == 503:
                raise RegistreIndisponible(f"503 : {detail}") from erreur
            raise ValueError(f"{erreur.code} : {detail}") from erreur

    def sante(self):
        """Etat du service et modele servi.

        Raises:
            RegistreIndisponible: aucun registre configure, alors qu'il est exige.
        """
        etat = self._appeler("/sante")
        if self.exiger_registre and not etat["registre"]:
            raise RegistreIndisponible(
                "le service n'a pas de registre : ses predictions echapperaient "
                "a la validation humaine")
        return etat

    def normaliser(self, textes):
        """Normalise des textes entiers ; un resultat par texte, dans l'ordre.

        Chaque resultat porte la sortie complete, les identifiants des phrases
        dans le registre, leurs confiances, la plus basse d'entre elles, et si
        toutes les phrases ont ete terminees par le modele.

        Raises:
            RegistreIndisponible: le registre ne repond pas ; rien n'est rendu.
            ValueError: un texte contient un mot trop long, ou le service le refuse.
        """
        decoupes = [decouper(t) for t in textes]
        phrases = [p for d in decoupes for p in d]
        resultats = []
        for debut in range(0, len(phrases), self.taille_lot):
            lot = phrases[debut:debut + self.taille_lot]
            resultats += self._appeler("/normaliser/lot", {"textes": lot})["resultats"]
        sortie, i = [], 0
        for texte, morceaux in zip(textes, decoupes):
            r = resultats[i:i + len(morceaux)]
            i += len(morceaux)
            confiances = [x["confiance"] for x in r]
            sortie.append({"entree": texte, "sortie": " ".join(x["sortie"] for x in r),
                           "ids": [x["id"] for x in r], "confiances": confiances,
                           "confiance": min(confiances) if confiances else None,
                           "complete": all(x["complete"] for x in r)})
        return sortie
