"""Le client de l'API, tel que l'appellerait la chaine d'ingestion de Sawti.

Une fausse API HTTP tourne dans un fil : le client passe par un vrai reseau
local, sans modele ni base de donnees.
"""

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from service.client import ClientNormaliseur, RegistreIndisponible, decouper


class FausseApi(BaseHTTPRequestHandler):
    """Repond comme service/api.py : une sortie par phrase, rang de confiance."""

    registre = True
    panne = False
    lots = []

    def log_message(self, *args):
        """Silencieux pendant les tests."""

    def repondre(self, code, corps):
        """Ecrit une reponse JSON."""
        donnees = json.dumps(corps).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(donnees)))
        self.end_headers()
        self.wfile.write(donnees)

    def do_GET(self):
        """Etat du service."""
        self.repondre(200, {"statut": "pret", "modele": "m", "revision": "r", "appareil": "cpu",
                            "variante": "int8", "phrases_calibration": 2000,
                            "registre": FausseApi.registre})

    def do_POST(self):
        """Un lot : chaque phrase rendue en majuscules, comme une fausse transcription."""
        textes = json.loads(self.rfile.read(int(self.headers["Content-Length"])))["textes"]
        if FausseApi.panne:
            return self.repondre(503, {"detail": "registre de validation injoignable"})
        if any(len(t.encode()) > 191 for t in textes):
            return self.repondre(422, {"detail": "texte trop long"})
        FausseApi.lots.append(len(textes))
        debut = sum(FausseApi.lots[:-1])
        self.repondre(200, {"resultats": [
            {"id": debut + i + 1, "entree": t, "sortie": t.upper(), "confiance": 0.5 + i / 1000,
             "confiance_brute": 0.97, "complete": "coupe" not in t}
            for i, t in enumerate(textes)]})


@pytest.fixture
def api():
    FausseApi.registre, FausseApi.panne, FausseApi.lots = True, False, []
    serveur = ThreadingHTTPServer(("127.0.0.1", 0), FausseApi)
    fil = threading.Thread(target=serveur.serve_forever, daemon=True)
    fil.start()
    yield f"http://127.0.0.1:{serveur.server_port}"
    serveur.shutdown()


# --- decoupage

def test_une_phrase_courte_reste_entiere():
    assert decouper("chrit 3 tomobilat") == ["chrit 3 tomobilat"]


def test_un_texte_long_est_coupe_aux_fins_de_phrase():
    texte = "salam labas? " + "kanbghik bzaf. " * 20
    morceaux = decouper(texte)
    assert all(len(m.encode()) <= 191 for m in morceaux)
    assert " ".join(morceaux).split() == texte.split()
    assert morceaux[0].startswith("salam labas?")


def test_une_phrase_sans_ponctuation_est_coupee_entre_les_mots():
    texte = " ".join(["mot"] * 100)
    morceaux = decouper(texte)
    assert len(morceaux) > 1 and all(len(m.encode()) <= 191 for m in morceaux)
    assert " ".join(morceaux) == texte


def test_un_mot_trop_long_est_refuse():
    with pytest.raises(ValueError, match="mot de plus de"):
        decouper("a" * 300)


def test_un_texte_vide_ne_donne_rien():
    assert decouper("   ") == []


# --- client

def test_le_client_verifie_que_le_registre_est_actif(api):
    assert ClientNormaliseur(api).sante()["registre"] is True
    FausseApi.registre = False
    with pytest.raises(RegistreIndisponible, match="validation humaine"):
        ClientNormaliseur(api).sante()
    assert ClientNormaliseur(api, exiger_registre=False).sante()["registre"] is False


def test_chaque_texte_retrouve_ses_morceaux_dans_l_ordre(api):
    textes = ["wach nta?", "salam. " + "kanbghik bzaf. " * 20, "chrit 3 tomobilat"]
    sortie = ClientNormaliseur(api).normaliser(textes)
    assert [s["entree"] for s in sortie] == textes
    assert sortie[0]["sortie"] == "WACH NTA?"
    assert sortie[1]["sortie"].split() == textes[1].upper().split()
    assert len(sortie[1]["ids"]) > 1 and sortie[0]["ids"] == [1]
    assert sortie[2]["confiance"] == min(m for m in sortie[2]["confiances"])


def test_les_lots_ne_depassent_pas_la_taille_maximale(api):
    ClientNormaliseur(api, taille_lot=3).normaliser([f"jomla {i}" for i in range(8)])
    assert FausseApi.lots == [3, 3, 2]


def test_un_texte_est_incomplet_si_un_morceau_est_coupe(api):
    s = ClientNormaliseur(api).normaliser(["hada coupe", "hada kamel"])
    assert [x["complete"] for x in s] == [False, True]


def test_registre_injoignable_arrete_tout(api):
    FausseApi.panne = True
    with pytest.raises(RegistreIndisponible, match="503"):
        ClientNormaliseur(api).normaliser(["salam"])


def test_rien_a_normaliser(api):
    assert ClientNormaliseur(api).normaliser(["", "  "]) == [
        {"entree": "", "sortie": "", "ids": [], "confiances": [], "confiance": None, "complete": True},
        {"entree": "  ", "sortie": "", "ids": [], "confiances": [], "confiance": None, "complete": True}]
    assert FausseApi.lots == []


# --- contre la vraie application, servie par uvicorn

@pytest.fixture
def vraie_api(tmp_path):
    import time

    import uvicorn

    from registre.depot import Registre
    from service.api import creer_app
    from service.calibration import Calibration

    class Faux:
        """Le modele remplace : une transcription connue, sinon le texte en majuscules."""

        nom, revision, appareil, variante = "modele-test", "rev-test", "cpu", "fp32"

        def normaliser(self, textes):
            """Une sortie, une confiance et une fin de sequence par texte."""
            return [({"chrit 3 tomobilat": "شريت 3 طوموبيلات"}.get(x, x.upper()), 0.95, True)
                    for x in textes]

    calibration = Calibration(tuple(0.90 + 0.001 * i for i in range(100)), "modele-test", "rev-test")
    registre = Registre(f"sqlite:///{(tmp_path / 'registre.db').as_posix()}")
    app = creer_app(Faux(), calibration, registre)
    serveur = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=0, log_level="error"))
    fil = threading.Thread(target=serveur.run, daemon=True)
    fil.start()
    while not serveur.started:
        time.sleep(0.05)
    port = serveur.servers[0].sockets[0].getsockname()[1]
    yield f"http://127.0.0.1:{port}", registre
    serveur.should_exit = True
    fil.join(timeout=5)


def test_contre_la_vraie_api_chaque_phrase_est_au_registre(vraie_api):
    url, registre = vraie_api
    client = ClientNormaliseur(url)
    assert client.sante()["registre"] is True
    r = client.normaliser(["chrit 3 tomobilat", "kanbghik bzaf. " * 15])
    assert r[0]["sortie"] == "شريت 3 طوموبيلات"
    assert len(r[1]["ids"]) > 1
    ids = [i for x in r for i in x["ids"]]
    lignes, total = registre.a_valider(par_page=100)
    assert total == len(ids) and sorted(ids) == sorted(x["id"] for x in lignes)
