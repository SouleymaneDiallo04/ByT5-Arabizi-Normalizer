"""Le ؟ n'est ajoute a une cible que si l'arabizi finit par un « ? » tape."""

import pandas as pd
import pytest

from donnees.restaurer_questions import restaurer, restaurer_fichier


@pytest.mark.parametrize("arabizi, arabe, attendu", [
    ("fin jat lbosTa?", "فين جات البوسطة", "فين جات البوسطة؟"),
    ("wach kant zwina ? ", "واش كانت زوينة ", "واش كانت زوينة؟"),
    ("chno??!", "شنو", "شنو؟"),
])
def test_une_question_tapee_retrouve_son_signe(arabizi, arabe, attendu):
    assert restaurer(arabizi, arabe) == attendu


@pytest.mark.parametrize("arabizi, arabe", [
    ("fin jat lbosTa", "فين جات البوسطة"),         # pas de « ? » tape
    ("fin jat lbosTa?", "فين جات البوسطة؟"),       # deja la
    ("wach nta? la", "واش نتا لا"),                # « ? » au milieu : place inconnue
    ("wach nta? fin?", "واش نتا؟ فين"),            # un ؟ ailleurs : on ne devine pas
    ("safi?", "صافي."),                            # une autre ponctuation finale
    ("ATM?", "ATM?"),                              # « ? » latin deja ecrit
    ("?", ""),                                     # cible vide
])
def test_les_autres_cibles_ne_changent_pas(arabizi, arabe):
    assert restaurer(arabizi, arabe) == arabe


def cadre(ids=("a", "b", "c")):
    return pd.DataFrame({"id": ids, "source": ["x", "x", "y"],
                         "transliteration": ["fin?", "fin", None],
                         "darija": ["فين", "فين", None],
                         "darija_norm": ["فين", "فين", None]})


def test_seule_la_cible_normalisee_change_et_le_bilan_compte_par_source():
    avant = cadre()
    apres, bilan = restaurer_fichier(avant)
    assert apres["darija_norm"].tolist()[:2] == ["فين؟", "فين"]
    assert pd.isna(apres["darija_norm"][2])
    autres = ["id", "source", "transliteration", "darija"]
    pd.testing.assert_frame_equal(apres[autres], avant[autres])
    assert bilan.to_dict() == {"x": 1}
    assert avant["darija_norm"][0] == "فين"  # le cadre recu reste intact


def test_un_fichier_de_test_est_refuse():
    with pytest.raises(ValueError, match="phrases du test"):
        restaurer_fichier(cadre(ids=("a", "terjama_1", "c")))
