"""L'application web : essayer une phrase, tableau de bord, polices locales.

Le modele n'est jamais appele : validation.modele est remplace, et le registre
est une base SQLite.
"""

import pytest
from fastapi.testclient import TestClient

from registre.depot import Registre
from validation import app as application
from validation import modele
from validation.app import creer_app

SANTE = {"statut": "pret", "modele": "sawti-nlp/byt5-arabizi-normalizer",
         "revision": "2db23bae3449c6d55d086d8a2206f2c536ca2cd0", "appareil": "cpu",
         "variante": "int8", "phrases_calibration": 2000, "registre": True}


def ligne(entree, sortie, confiance):
    return {"entree": entree, "entree_propre": entree, "sortie": sortie,
            "confiance": confiance, "confiance_brute": 0.95, "complete": True,
            "revision": "rev-test"}


@pytest.fixture
def registre(tmp_path):
    r = Registre(f"sqlite:///{(tmp_path / 'registre.db').as_posix()}")
    r.creer_tables()
    return r


@pytest.fixture
def service(monkeypatch, registre):
    """Un faux service du modele, qui enregistre comme le vrai."""
    appels = []

    def normaliser(url, texte, delai=modele.DELAI):
        appels.append(texte)
        if texte == "trop long":
            raise modele.ErreurService("Le texte dépasse 191 octets.", 422)
        if texte == "panne":
            raise modele.ErreurService("Le registre de validation est injoignable.", 503)
        i = registre.enregistrer([ligne(texte, "شريت 3 طوموبيلات", 0.73)])[0]
        return {"id": i, "entree": texte, "sortie": "شريت 3 طوموبيلات",
                "confiance": 0.73, "confiance_brute": 0.97, "complete": True}

    monkeypatch.setattr(modele, "normaliser", normaliser)
    monkeypatch.setattr(modele, "sante", lambda url, delai=modele.DELAI_SANTE: SANTE)
    application.ETAT_SERVICE.vider()
    return appels


@pytest.fixture
def client(registre, service):
    with TestClient(creer_app(registre)) as c:
        yield c


# --- registre

def test_bilan_compte_chaque_statut(registre):
    ids = registre.enregistrer([ligne(f"j{i}", "ج", 0.5) for i in range(4)])
    registre.valider(ids[0], "confirmee", "Awa")
    registre.valider(ids[1], "corrigee", "Awa", correction="جج")
    registre.valider(ids[1], "confirmee", "Awa")
    assert registre.bilan() == {"total": 4, "a_valider": 2, "confirmee": 2,
                                "corrigee": 0, "ecartee": 0, "decisions": 3}


def test_bilan_d_un_registre_vide(registre):
    assert registre.bilan() == {"total": 0, "a_valider": 0, "confirmee": 0,
                                "corrigee": 0, "ecartee": 0, "decisions": 0}


# --- essayer

def test_l_accueil_est_la_page_d_essai(client):
    page = client.get("/").text
    assert 'name="texte"' in page and "Essayer" in page
    assert "chrit 3 tomobilat" in page          # exemples cliquables


def test_une_phrase_essayee_est_enregistree_puis_affichee(client, registre, service):
    r = client.post("/essayer", data={"texte": "chrit 3 tomobilat"}, follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/?id=1"
    page = client.get("/?id=1").text
    assert "شريت 3 طوموبيلات" in page
    assert '>chrit 3 tomobilat</textarea>' in page   # la phrase reste modifiable
    assert "73 %" in page                        # plus sure que 73 % des phrases
    assert 'href="/prediction/1"' in page        # valider cette prediction
    assert service == ["chrit 3 tomobilat"]
    assert registre.bilan()["a_valider"] == 1


def test_les_chiffres_lettres_sont_reperes(client):
    client.post("/essayer", data={"texte": "chrit 3 tomobilat"})
    page = client.get("/?id=1").text
    assert '<mark class="chiffre">3</mark>' in page


@pytest.mark.parametrize("texte, code, message", [
    ("trop long", 422, "191 octets"),
    ("panne", 503, "registre de validation est injoignable"),
    ("   ", 422, "Saisir une phrase"),
])
def test_une_erreur_du_service_est_expliquee(client, texte, code, message):
    r = client.post("/essayer", data={"texte": texte})
    assert r.status_code == code and message in r.text
    assert f'>{texte.strip()}</textarea>' in r.text or texte.strip() == ""


def test_service_injoignable(client, monkeypatch):
    def panne(url, texte, delai=modele.DELAI):
        raise modele.ErreurService("Le service du modèle ne répond pas.", 502)
    monkeypatch.setattr(modele, "normaliser", panne)
    r = client.post("/essayer", data={"texte": "salam"})
    assert r.status_code == 502 and "ne répond pas" in r.text


def test_un_id_inconnu_ne_montre_rien(client):
    assert client.get("/?id=999").status_code == 404


# --- navigation, tableau de bord

def test_la_liste_a_valider_a_sa_propre_adresse(client, registre):
    registre.enregistrer([ligne("salam", "سلام", 0.2)])
    page = client.get("/a-valider").text
    assert page.count('class="prediction"') == 1


def test_l_en_tete_montre_le_modele_et_la_file(client, registre):
    registre.enregistrer([ligne("salam", "سلام", 0.2)])
    page = client.get("/a-valider").text
    assert "2db23ba" in page and "int8" in page
    assert 'class="compteur">1<' in page


def test_l_en_tete_reste_lisible_si_le_service_ne_repond_pas(client, monkeypatch):
    def panne(url, delai=modele.DELAI_SANTE):
        raise modele.ErreurService("injoignable", 502)
    monkeypatch.setattr(modele, "sante", panne)
    application.ETAT_SERVICE.vider()
    page = client.get("/a-valider")
    assert page.status_code == 200 and "Service du modèle injoignable" in page.text


def test_tableau_de_bord(client, registre):
    ids = registre.enregistrer([ligne(f"j{i}", "ج", 0.5) for i in range(3)])
    registre.valider(ids[0], "corrigee", "Awa", correction="جج")
    page = client.get("/tableau-de-bord").text
    assert 'data-mesure="total">3<' in page
    assert 'data-mesure="corrigee">1<' in page
    assert "2000" in page                        # phrases de calibration


# --- ressources locales

@pytest.mark.parametrize("chemin", ["/statique/app.css", "/statique/polices/plex-arabic-400.woff2",
                                    "/statique/polices/OFL.txt"])
def test_les_ressources_sont_servies_sans_internet(client, chemin):
    assert client.get(chemin).status_code == 200


def test_aucune_ressource_externe(client):
    for page in ("/", "/a-valider", "/historique", "/tableau-de-bord"):
        texte = client.get(page).text
        assert "http://" not in texte.replace("http://127.0.0.1", "") and "https://" not in texte, page


# --- client du service

def test_le_client_du_service_traduit_les_erreurs(monkeypatch):
    import urllib.error

    def refus(*a, **k):
        raise urllib.error.URLError("refus")
    monkeypatch.setattr(modele.urllib.request, "urlopen", refus)
    with pytest.raises(modele.ErreurService, match="ne répond pas") as e:
        modele.normaliser("http://127.0.0.1:1", "salam")
    assert e.value.code == 502
