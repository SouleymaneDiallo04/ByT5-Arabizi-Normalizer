"""Application web du normaliseur : essayer, valider, suivre.

Lancer depuis la racine du depot, la base designee par DATABASE_URL et le
service du modele par API_URL :
    uvicorn validation.app:app --port 8001

Quatre ecrans :
  - Essayer (accueil) : une phrase en arabizi, envoyee au service du modele, qui
    l'enregistre dans le registre ; sa sortie s'affiche avec sa confiance ;
  - A valider : les predictions en attente, les moins sures d'abord. Chacune se
    confirme, se corrige ou s'ecarte ;
  - Historique : les decisions prises ;
  - Tableau de bord : le registre en chiffres, et le modele servi.

L'application n'embarque pas le modele : elle le demande au service
(validation/modele.py). Polices et feuilles de style sont servies localement,
pour fonctionner sans Internet. Pas d'authentification : l'outil tourne en
local, et docker compose ne publie son port que sur la machine.
"""

import os
import re
import time
import unicodedata
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import quote, unquote

from fastapi import FastAPI, Form, HTTPException, Query, Request
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from markupsafe import Markup, escape

from donnees.normalisation import contient_vocalisation
from registre.depot import Registre
from registre.schema import DECISIONS, MOTIFS
from validation import modele

PAR_PAGE = 20
COOKIE = "validateur"
UN_AN = 365 * 24 * 3600
# Pages ou revenir apres une decision. Liste fermee : une adresse reprise telle
# quelle du formulaire ferait de l'interface un redirecteur ouvert.
RETOURS = {"suivante": "/suivante", "historique": "/historique"}
GABARITS = Jinja2Templates(directory=Path(__file__).parent / "gabarits")
STATIQUE = Path(__file__).parent / "statique"
API_URL = os.environ.get("API_URL", "http://127.0.0.1:8000")
# Phrases proposees sur la page d'essai, celles de la documentation de l'API.
EXEMPLES = ("chrit 3 tomobilat", "kanbghik bzaf", "wach nta labas?", "fin katskn?")
# Chiffres qui notent aussi des lettres en arabizi : 3 pour ع, 7 pour ح...
CHIFFRES_LETTRES = re.compile(r"[2356789]")
LIBELLES = {"a_valider": "à valider", "confirmee": "confirmée",
            "corrigee": "corrigée", "ecartee": "écartée"}


class EtatService:
    """Etat du service du modele, garde quelques secondes.

    Chaque page l'affiche dans son en-tete : sans ce cache, un service arrete
    ferait attendre chaque page le temps du delai de connexion.
    """

    DUREE = 15

    def __init__(self):
        """Commence sans etat connu."""
        self.vider()

    def vider(self):
        """Oublie l'etat garde."""
        self.lu, self.etat, self.message = 0.0, None, None

    def lire(self):
        """Rend (etat, message d'erreur), en interrogeant le service si besoin."""
        if time.monotonic() - self.lu > self.DUREE:
            try:
                self.etat, self.message = modele.sante(API_URL), None
            except modele.ErreurService as erreur:
                self.etat, self.message = None, str(erreur)
            self.lu = time.monotonic()
        return self.etat, self.message


ETAT_SERVICE = EtatService()


def chiffres(texte):
    """L'arabizi, ses chiffres-lettres balises : le modele doit lire chacun en contexte."""
    return Markup(CHIFFRES_LETTRES.sub(
        lambda m: f'<mark class="chiffre">{m.group()}</mark>', str(escape(texte))))


GABARITS.env.filters["chiffres"] = chiffres
GABARITS.env.tests["avec_chiffres"] = lambda texte: bool(CHIFFRES_LETTRES.search(texte or ""))
GABARITS.env.globals["LIBELLES"] = LIBELLES


def propre(texte):
    """Le texte tel qu'il est compare et enregistre : NFKC, espaces reduites."""
    return " ".join(unicodedata.normalize("NFKC", texte or "").split())


def verifier(decision, texte, sortie, motif, validateur):
    """Rend (correction, None) si la decision tient, (None, message) sinon.

    Rien n'est corrige a la place du validateur : une saisie qui ne correspond
    pas au bouton choisi est refusee avec un message, jamais reinterpretee.
    """
    if not propre(validateur):
        return None, "Indiquer votre nom avant de valider."
    if decision not in DECISIONS:
        return None, "Décision inconnue."
    texte, sortie = propre(texte), propre(sortie)
    if decision == "confirmee":
        if texte != sortie:
            return None, ("Le texte a été modifié : utiliser « Corriger », ou "
                          "rétablir la sortie du modèle.")
        return None, None
    if decision == "ecartee":
        if motif not in MOTIFS:
            return None, "Choisir un motif pour écarter la phrase."
        return None, None
    if not texte:
        return None, ("La correction est vide : utiliser « Écarter » si la "
                      "phrase est inutilisable.")
    if texte == sortie:
        return None, "Le texte n'a pas été modifié : utiliser « Confirmer »."
    if contient_vocalisation(texte):
        return None, ("La correction contient de la vocalisation, que la "
                      "convention de sortie n'écrit pas. Retirer les signes : "
                      "rien n'est retiré à votre place.")
    return texte, None


def nombre_de_pages(total):
    """Nombre de pages pour afficher un total de lignes, au moins une."""
    return max(1, -(-total // PAR_PAGE))


def creer_app(registre=None):
    """Construit l'application. Les tests y injectent un registre SQLite."""

    @asynccontextmanager
    async def cycle(app):
        """Ouvre le registre au demarrage.

        Raises:
            RuntimeError: DATABASE_URL non definie.
        """
        r = registre
        if r is None:
            url = os.environ.get("DATABASE_URL")
            if not url:
                raise RuntimeError("DATABASE_URL non définie : l'interface "
                                   "n'a aucun registre à lire.")
            r = Registre(url)
        r.creer_tables()
        app.state.registre = r
        yield

    app = FastAPI(title="Normaliseur d'arabizi : application", version="1.0.0",
                  lifespan=cycle)
    app.mount("/statique", StaticFiles(directory=STATIQUE), name="statique")

    def rendre(request, gabarit, contexte, status_code=200):
        """Rend une page, avec l'etat du service et la file d'attente dans l'en-tete."""
        etat, message = ETAT_SERVICE.lire()
        _, en_attente = request.app.state.registre.a_valider(1, 1)
        return GABARITS.TemplateResponse(
            request, gabarit, {**contexte, "service": etat, "service_erreur": message,
                               "en_attente": en_attente},
            status_code=status_code)

    def page_essai(request, texte="", resultat=None, erreur=None, status_code=200):
        """Page d'essai, avec un resultat ou une erreur."""
        return rendre(request, "essayer.html",
                      {"texte": texte, "resultat": resultat, "erreur": erreur,
                       "exemples": EXEMPLES, "actif": "essayer"}, status_code)

    def lire(request, prediction_id):
        """La prediction demandee.

        Raises:
            HTTPException: 404 si elle est inconnue.
        """
        p = request.app.state.registre.prediction(prediction_id)
        if p is None:
            raise HTTPException(404, "prédiction inconnue")
        return p

    def page_prediction(request, p, texte, validateur, depuis, message=None):
        """Page d'une prediction ; avec un message d'erreur, elle est rendue en 422."""
        return rendre(request, "prediction.html",
                      {"p": p, "texte": texte, "validateur": validateur,
                       "depuis": depuis, "erreur": message, "motifs": MOTIFS,
                       "actif": "valider"},
                      status_code=422 if message else 200)

    @app.get("/", summary="Essayer le normaliseur sur une phrase")
    def essayer(request: Request, id: int | None = Query(None, ge=1)):
        """Page d'essai ; avec id, affiche la prédiction enregistrée pour cette phrase."""
        if id is None:
            return page_essai(request)
        p = lire(request, id)
        return page_essai(request, texte=p["entree"], resultat=p)

    @app.post("/essayer", summary="Normaliser une phrase saisie")
    def essai(request: Request, texte: str = Form("")):
        """Envoie la phrase au service du modèle, qui l'enregistre dans le registre.

        Une erreur du service est expliquée sur la page, avec son code : 422 pour une
        phrase refusée, 503 si le registre ne répond pas, 502 si le service est absent.
        """
        if not texte.strip():
            return page_essai(request, texte, erreur="Saisir une phrase en arabizi.",
                              status_code=422)
        try:
            r = modele.normaliser(API_URL, texte)
        except modele.ErreurService as erreur:
            return page_essai(request, texte, erreur=str(erreur), status_code=erreur.code)
        if r.get("id") is None:
            # Service lance sans registre : la phrase n'attend aucune validation.
            return page_essai(request, texte, resultat={**r, "statut": None})
        return RedirectResponse(f"/?id={r['id']}", status_code=303)

    @app.get("/a-valider", summary="Prédictions à valider, les moins sûres d'abord")
    def liste(request: Request, page: int = Query(1, ge=1)):
        """Affiche les prédictions en attente, les moins sûres d'abord."""
        lignes, total = request.app.state.registre.a_valider(page, PAR_PAGE)
        return rendre(request, "liste.html", {
            "lignes": lignes, "total": total, "page": page,
            "pages": nombre_de_pages(total), "actif": "valider"})

    @app.get("/suivante", summary="Ouvrir la prédiction la moins sûre en attente")
    def suivante(request: Request):
        """Ouvre la prédiction en attente la moins sûre, ou la liste s'il n'en reste pas."""
        i = request.app.state.registre.premiere_a_valider()
        return RedirectResponse(f"/prediction/{i}" if i else "/a-valider", status_code=303)

    @app.get("/prediction/{prediction_id}", summary="Ouvrir une prédiction")
    def ouvrir(request: Request, prediction_id: int, depuis: str = "suivante"):
        """Affiche une prédiction, avec sa dernière correction s'il y en a une."""
        p = lire(request, prediction_id)
        d = p["derniere"]
        texte = d["correction"] if d and d["decision"] == "corrigee" else p["sortie"]
        return page_prediction(request, p, texte,
                               unquote(request.cookies.get(COOKIE, "")),
                               depuis if depuis in RETOURS else "suivante")

    @app.post("/prediction/{prediction_id}",
              summary="Confirmer, corriger ou écarter une prédiction")
    def decider(request: Request, prediction_id: int,
                decision: str = Form(...), texte: str = Form(""),
                motif: str = Form(""), validateur: str = Form(""),
                remarque: str = Form(""), depuis: str = Form("suivante")):
        """Enregistre la décision du validateur.

        Une saisie incohérente est refusée avec un message (422) : rien n'est corrigé
        à la place du validateur. La décision s'ajoute aux précédentes.
        """
        p = lire(request, prediction_id)
        depuis = depuis if depuis in RETOURS else "suivante"
        correction, message = verifier(decision, texte, p["sortie"], motif,
                                       validateur)
        if message:
            return page_prediction(request, p, texte, validateur, depuis, message)
        nom = propre(validateur)
        request.app.state.registre.valider(
            prediction_id, decision, nom, correction=correction,
            motif=motif or None, remarque=remarque)
        reponse = RedirectResponse(RETOURS[depuis], status_code=303)
        reponse.set_cookie(COOKIE, quote(nom), max_age=UN_AN, httponly=True,
                           samesite="lax")
        return reponse

    @app.get("/historique", summary="Décisions prises, les plus récentes d'abord")
    def historique(request: Request, page: int = Query(1, ge=1)):
        """Affiche les décisions prises, les plus récentes d'abord."""
        lignes, total = request.app.state.registre.historique(page, PAR_PAGE)
        return rendre(request, "historique.html", {
            "lignes": lignes, "total": total, "page": page,
            "pages": nombre_de_pages(total), "motifs": MOTIFS, "actif": "historique"})

    @app.get("/tableau-de-bord", summary="Le registre en chiffres et le modèle servi")
    def tableau(request: Request):
        """Compte les prédictions par statut et rappelle le modèle servi."""
        return rendre(request, "tableau.html",
                      {"bilan": request.app.state.registre.bilan(), "actif": "tableau"})

    return app


app = creer_app()
