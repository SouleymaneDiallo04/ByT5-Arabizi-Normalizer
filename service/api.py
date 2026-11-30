"""API REST du normaliseur (EF-04, EF-06), documentee au format OpenAPI.

Lancer depuis la racine du depot :
    uvicorn service.api:app --port 8000
La page Swagger est alors sur http://localhost:8000/docs.
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.exc import InterfaceError, OperationalError

from registre.depot import Registre
from service.calibration import Calibration
from service.config import CALIBRATION, DATABASE_URL, MAX_LOT
from service.normaliseur import MAX_OCTETS, Normaliseur, nettoyer

DESCRIPTION = """
Transcrit l'**arabizi marocain**, le darija écrit en lettres latines et en
chiffres, en **darija en écriture arabe**. Le modèle change l'alphabet ; il ne
traduit pas.

La `confiance` est un **rang** : la part des phrases du jeu de développement
dont la sortie était moins sûre. À 0,10, neuf phrases sur dix étaient plus
sûres ; les rangs les plus bas désignent les sorties à faire relire.

Relié au registre de validation, le service enregistre chaque prédiction
avant de répondre, et la réponse porte son `id` : elle attend d'être
confirmée ou corrigée sur l'interface de validation. Si le registre ne répond
pas, le service renvoie 503 plutôt qu'une prédiction qui échapperait à la
validation.
"""


def verifier_texte(texte):
    """Refuse ce que le modele ne peut pas traiter en entier."""
    propre = nettoyer(texte)
    if not propre:
        raise ValueError("texte vide")
    octets = len(propre.encode("utf-8"))
    if octets > MAX_OCTETS:
        raise ValueError(
            f"{octets} octets, au-delà des {MAX_OCTETS} que lit le modèle : "
            "découper le texte en phrases")
    return texte


class Requete(BaseModel):
    """Une phrase à normaliser."""

    texte: str = Field(description="Une phrase en arabizi.",
                       examples=["chrit 3 tomobilat"])

    @field_validator("texte")
    @classmethod
    def _verifier(cls, texte):
        """Refuse une phrase vide ou trop longue."""
        return verifier_texte(texte)


class RequeteLot(BaseModel):
    """Plusieurs phrases à normaliser en une seule requête."""

    textes: list[str] = Field(
        min_length=1, max_length=MAX_LOT,
        description=f"De 1 à {MAX_LOT} phrases en arabizi.",
        examples=[["chrit 3 tomobilat", "kanbghik bzaf"]])

    @field_validator("textes")
    @classmethod
    def _verifier(cls, textes):
        """Refuse le lot des qu'une phrase est invalide, en indiquant laquelle."""
        for i, texte in enumerate(textes):
            try:
                verifier_texte(texte)
            except ValueError as erreur:
                raise ValueError(f"phrase {i} : {erreur}") from None
        return textes


class Resultat(BaseModel):
    """Une phrase normalisée, sa confiance et son identifiant dans le registre."""

    id: int | None = Field(
        default=None,
        description="Identifiant de la prédiction dans le registre de "
                    "validation ; null si le service n'enregistre pas.")
    entree: str = Field(description="Le texte reçu, tel quel.")
    sortie: str = Field(description="Sa transcription en écriture arabe.")
    confiance: float = Field(
        ge=0, le=1,
        description="Rang de la confiance parmi les phrases du jeu de "
                    "développement, en centièmes (PO-05).")
    confiance_brute: float = Field(
        ge=0, le=1,
        description="Probabilité moyenne par octet produit. Elle se concentre "
                    "entre 0,92 et 1 et se lit par son rang.")
    complete: bool = Field(
        description="Faux si la sortie a atteint la longueur maximale avant que "
                    "le modèle termine la phrase : elle est alors tronquée.")


class ReponseLot(BaseModel):
    """Les résultats d'un lot."""

    resultats: list[Resultat] = Field(
        description="Un résultat par phrase, dans l'ordre de la requête.")


class Sante(BaseModel):
    """L'état du service et le modèle qu'il sert."""

    statut: str = Field(description="`pret` dès que le modèle est chargé.")
    modele: str = Field(description="Dépôt Hugging Face ou dossier du modèle.")
    revision: str = Field(description="Révision exacte du modèle.")
    appareil: str = Field(description="`cpu` ou `cuda`.")
    variante: str = Field(description="`int8` si le modèle est quantifié, `fp32` sinon.")
    phrases_calibration: int = Field(
        description="Nombre de phrases ayant servi à calibrer la confiance.")
    registre: bool = Field(
        description="Vrai si un registre est configuré. Sinon, les prédictions "
                    "ne sont pas soumises à la validation humaine.")


INDISPONIBLE = {503: {"description": "Registre de validation injoignable : "
                                     "aucune prédiction n'est rendue."}}


def creer_app(normaliseur=None, calibration=None, registre=None):
    """Construit l'application. Les tests y injectent un faux modele et un
    registre SQLite ; sans registre injecte, DATABASE_URL decide."""

    @asynccontextmanager
    async def cycle(app):
        """Charge le modele, controle la calibration et prepare le registre.

        Raises:
            RuntimeError: calibration faite pour un autre modele.
        """
        n = normaliseur or Normaliseur()
        c = calibration or Calibration.charger(CALIBRATION)
        # Un rang calcule sur les confiances d'un autre modele serait faux sans
        # que rien ne le signale : on refuse de demarrer.
        if (c.modele, c.revision, c.variante) != (n.nom, n.revision, n.variante):
            raise RuntimeError(
                f"calibration de {c.modele}@{c.revision} en {c.variante}, modèle "
                f"servi {n.nom}@{n.revision} en {n.variante} : relancer "
                "python -m service.calibrer")
        r = registre
        if r is None and DATABASE_URL:
            r = Registre(DATABASE_URL)
        if r is not None:
            r.creer_tables()
        app.state.normaliseur, app.state.calibration = n, c
        app.state.registre = r
        yield

    app = FastAPI(title="ByT5 Arabizi Normalizer", version="1.0.0",
                  description=DESCRIPTION, lifespan=cycle)

    def traiter(request, textes):
        """Normalise des textes et les enregistre avant de les rendre.

        Args:
            request: requete, par laquelle passent le modele, la calibration et
                le registre.
            textes: textes deja verifies.

        Returns:
            un Resultat par texte, dans l'ordre.

        Raises:
            HTTPException: 503 si le registre est actif mais injoignable.
        """
        n, c = request.app.state.normaliseur, request.app.state.calibration
        r = request.app.state.registre
        propres = [nettoyer(t) for t in textes]
        sorties = n.normaliser(propres)
        lignes = [{"entree": t, "entree_propre": p, "sortie": s,
                   "confiance": c.rang(brute),
                   "confiance_brute": round(brute, 4), "complete": complete,
                   # La variante fait partie du modele servi : int8 et fp32
                   # ne rendent pas tout a fait les memes sorties.
                   "revision": f"{n.revision}:{n.variante}"}
                  for t, p, (s, brute, complete) in zip(textes, propres, sorties)]
        ids = [None] * len(lignes)
        if r is not None:
            # La directive veut que toute prediction passe par la validation :
            # une prediction rendue sans etre enregistree y echapperait sans
            # que rien ne le signale.
            try:
                ids = r.enregistrer(lignes)
            except (OperationalError, InterfaceError) as erreur:
                raise HTTPException(
                    503, "registre de validation injoignable : la prédiction "
                         "n'est pas rendue faute de pouvoir être enregistrée"
                ) from erreur
        return [Resultat(id=i, entree=x["entree"], sortie=x["sortie"],
                         confiance=x["confiance"],
                         confiance_brute=x["confiance_brute"],
                         complete=x["complete"])
                for i, x in zip(ids, lignes)]

    @app.post("/normaliser", response_model=Resultat,
              summary="Normaliser une phrase", responses=INDISPONIBLE)
    def normaliser(requete: Requete, request: Request):
        """Transcrit une phrase en arabizi vers la darija en écriture arabe.

        Si le registre est actif, la prédiction est enregistrée avant la réponse et
        attend une validation humaine ; `id` permet de la retrouver.

        Une phrase vide ou de plus de 191 octets est refusée (422).
        """
        return traiter(request, [requete.texte])[0]

    @app.post("/normaliser/lot", response_model=ReponseLot,
              summary="Normaliser un lot de phrases (EF-06)",
              responses=INDISPONIBLE)
    def normaliser_lot(requete: RequeteLot, request: Request):
        """Transcrit plusieurs phrases et rend les résultats dans le même ordre.

        Si une seule phrase est invalide, tout le lot est refusé (422), et le
        message indique laquelle. Chaque prédiction est enregistrée comme avec
        `/normaliser`.
        """
        return ReponseLot(resultats=traiter(request, requete.textes))

    @app.get("/sante", response_model=Sante,
             summary="État du service et modèle servi")
    def sante(request: Request):
        """Indique le modèle servi, sa variante et si le registre est actif.

        `registre` à `false` signifie que les prédictions ne sont pas enregistrées, et
        échappent donc à la validation humaine. `true` indique qu'un registre est
        configuré, sans vérifier que sa base répond.
        """
        n, c = request.app.state.normaliseur, request.app.state.calibration
        return {"statut": "pret", "modele": n.nom, "revision": n.revision,
                "appareil": n.appareil, "variante": n.variante,
                "phrases_calibration": len(c.scores),
                "registre": request.app.state.registre is not None}

    return app


app = creer_app()
