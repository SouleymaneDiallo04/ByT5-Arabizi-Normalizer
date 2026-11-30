"""La boucle de feedback, du service jusqu'au fichier d'entrainement.

Sans modele, sans reseau et sans GPU : une prediction est enregistree, validee,
exportee puis ajoutee au corpus. La directive du cadrage demande que les
corrections alimentent le reentrainement ; ce test verifie qu'elles y arrivent,
et que le jeu de test en reste absent.
"""

import pandas as pd
import pytest

from donnees.ajouter_source import integrer
from donnees.normalisation import cle_arabe, cle_latine, normaliser_cible
from registre.depot import Registre
from registre.exporter import exporter


def corpus(lignes):
    """Un fichier du corpus : memes colonnes que train.csv."""
    d = pd.DataFrame(lignes, columns=["id", "darija", "transliteration", "source"])
    return d.assign(key_ar=d["darija"].map(cle_arabe),
                    key_la=d["transliteration"].map(cle_latine),
                    conflit=False, suspect=False,
                    darija_norm=d["darija"].map(normaliser_cible))


@pytest.fixture
def registre(tmp_path):
    """Un registre SQLite vide."""
    r = Registre(f"sqlite:///{(tmp_path / 'registre.db').as_posix()}")
    r.creer_tables()
    return r


def prediction(entree, sortie):
    """Une prediction comme le service l'enregistre."""
    return {"entree": entree, "entree_propre": entree, "sortie": sortie,
            "confiance": 0.2, "confiance_brute": 0.95, "complete": True,
            "revision": "rev-test:int8"}


def test_une_correction_arrive_dans_le_fichier_d_entrainement(registre, tmp_path):
    train = corpus([("a", "صافي", "safi", "x")])
    dev = corpus([("b", "واخا", "wakha", "x")])
    test = corpus([("terjama_0000", "الله يسعد الماسا", "lays3d lmasa", "x")])
    chemin_test = tmp_path / "test_real.csv"
    test.to_csv(chemin_test, index=False, encoding="utf-8-sig")

    corrigee, confirmee, ecartee, du_test = registre.enregistrer([
        prediction("fin ghadi", "فين غادى"),
        prediction("chno smitek", "شنو سميتك"),
        prediction("asdf", "اسدف"),
        prediction("lays3d lmasa", "ليسعد لماسا"),
    ])
    registre.valider(corrigee, "corrigee", "V", correction="فين غادي")
    registre.valider(confirmee, "confirmee", "V")
    registre.valider(ecartee, "ecartee", "V", motif="entree_inutilisable")
    registre.valider(du_test, "corrigee", "V", correction="الله يسعد الماسا")
    assert registre.a_valider()[1] == 0

    export = tmp_path / "registre.csv"
    bilan = exporter(registre, export, chemin_test, avec_confirmations=True)
    assert bilan["retirees_test"] == 1 and bilan["ecrites"] == 2

    nouvelles, _ = integrer(pd.read_csv(export), train, dev, test)
    assert dict(zip(nouvelles["transliteration"], nouvelles["darija_norm"])) == {
        "fin ghadi": "فين غادي", "chno smitek": "شنو سميتك"}
    assert set(nouvelles["source"]) == {"registre"}
    assert list(nouvelles.columns) == list(train.columns)


def test_le_jeu_de_test_est_retire_meme_sans_l_export(registre):
    """Le second garde-fou tient seul : ajouter_source ecarte aussi le test."""
    train = corpus([("a", "صافي", "safi", "x")])
    test = corpus([("terjama_0000", "الله يسعد الماسا", "lays3d lmasa", "x")])
    fuite = pd.DataFrame([("r1", "شي حاجة خرى", "lays3d lmasa", "registre")],
                         columns=["id", "darija", "transliteration", "source"])
    nouvelles, bilan = integrer(fuite, train, train, test)
    assert len(nouvelles) == 0 and bilan["fuites vers le test"] == 1
