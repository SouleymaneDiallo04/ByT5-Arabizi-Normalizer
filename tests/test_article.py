"""L'article, ses figures et ses citations restent fideles aux mesures.

Un chiffre recopie a la main peut etre faux sans que rien ne le signale. Les deux
tableaux de resultats de l'article sont donc compares a mesures.json, et les
figures du depot a ce que tracer.py dessine.
"""

import json
import re
import sys
from pathlib import Path

import pytest

from docs.figures import tracer

RACINE = Path(__file__).resolve().parents[1]
DOCS = RACINE / "docs"
sys.path.insert(0, str(DOCS / "_ext"))

from typographie import FINE, GAUCHE_DROITE, INSECABLE, typographier  # noqa: E402

MESURES = json.loads((DOCS / "figures/mesures.json").read_text(encoding="utf-8"))


def lire(nom):
    """Une page de la documentation, avec des espaces ordinaires."""
    return (DOCS / nom).read_text(encoding="utf-8").replace(INSECABLE, " ")


def points(mesure):
    """Un ecart en points de pourcentage, avec son signe et son intervalle."""
    v = [f"{100 * mesure[c]:+.1f}".replace(".", ",").replace("-", "−")
         for c in ("valeur", "bas", "haut")]
    return f"{v[0]} [{v[1]} ; {v[2]}]"


def ecart_cer(mesure):
    """Un ecart de CER sur quatre decimales, avec son signe et son intervalle."""
    v = [f"{mesure[c]:+.4f}".replace(".", ",").replace("-", "−")
         for c in ("valeur", "bas", "haut")]
    return f"{v[0]} [{v[1]} ; {v[2]}]"


def test_les_figures_sont_a_jour():
    for nom, attendu in tracer.dessiner().items():
        ecrit = (tracer.FRAGMENTS / nom).read_text(encoding="utf-8")
        assert ecrit == attendu, f"{nom} : relancer python -m docs.figures.tracer"


@pytest.mark.parametrize("systeme", MESURES["systemes"], ids=lambda s: s["cle"])
def test_le_tableau_des_resultats_reprend_les_mesures(systeme):
    ligne = " | ".join([tracer.avec_intervalle(systeme["cer"], tracer.cer),
                        tracer.avec_intervalle(systeme["wer"], tracer.pourcent),
                        tracer.avec_intervalle(systeme["sa"], tracer.pourcent)])
    nom = systeme["nom"]
    if systeme["cle"] == "questions":
        nom = f"**{nom}**"
    assert f"| {nom} | {ligne} |".replace(INSECABLE, " ") in lire("article.md")


@pytest.mark.parametrize("cle, nom", [("melange3 - baseline", "Mélange 3 − baseline"),
                                      ("melange3 - reference", "Mélange 3 − corpus seul"),
                                      ("candidat - melange3", "Sans DODa-10K − mélange 3"),
                                      ("questions - melange3", "Questions − mélange 3"),
                                      ("questions - baseline", "Questions − baseline")])
def test_le_tableau_des_ecarts_reprend_les_mesures(cle, nom):
    e = MESURES["ecarts"][cle]
    ligne = f"| {nom} | {ecart_cer(e['cer'])} | {points(e['wer'])} | {points(e['sa'])} |"
    assert ligne in lire("article.md")


def test_les_conclusions_de_l_article_suivent_les_intervalles():
    """Si une mesure change de conclusion, ces phrases de l'article sont a revoir."""
    def etabli(m):
        return m["bas"] > 0 or m["haut"] < 0

    baseline, seul = (MESURES["ecarts"][c]
                      for c in ("melange3 - baseline", "melange3 - reference"))
    assert [etabli(baseline[m]) for m in ("cer", "wer", "sa")] == [True] * 3
    assert [etabli(seul[m]) for m in ("cer", "wer", "sa")] == [False, False, True]
    servi = MESURES["ecarts"]["questions - melange3"]
    assert [etabli(servi[m]) for m in ("cer", "wer", "sa")] == [True, True, False]
    assert [etabli(MESURES["ecarts"]["questions - baseline"][m])
            for m in ("cer", "wer", "sa")] == [True] * 3
    article = lire("article.md")
    assert "ces deux écarts sont\nétablis. Son gain de SA ne l'est pas.**" in article
    assert "Face à la baseline, les trois écarts sont établis." in article
    assert "seul le gain de SA est établi." in article


def test_les_chiffres_repetes_dans_le_texte_suivent_les_mesures():
    article = lire("article.md")
    s = {x["cle"]: x for x in MESURES["systemes"]}
    baisse = 1 - s["melange3"]["cer"]["valeur"] / s["baseline"]["cer"]["valeur"]
    gain = 1 - s["questions"]["cer"]["valeur"] / s["baseline"]["cer"]["valeur"]
    attendus = {
        f"réduit le CER\nde {100 * baisse:.0f} %",
        f"réduit le CER de la baseline de {100 * gain:.0f} %",
        tracer.pourcent(MESURES["mots isoles"]["sa"]["valeur"]),
        tracer.pourcent(MESURES["phrases entieres"]["sa"]["valeur"]),
        tracer.pourcent(MESURES["longueurs"][0]["melange3"]["valeur"]),
        tracer.pourcent(MESURES["longueurs"][-1]["melange3"]["valeur"]),
        *(tracer.cer(r["melange3"]["valeur"]) for r in MESURES["regions"]
          if r["nom"] in ("Guelmim", "Nador")),
    }
    absents = {a for a in attendus
               if " ".join(a.replace(INSECABLE, " ").split()) not in " ".join(article.split())}
    assert absents == set()
    for page in ("article.md", "index.md", "../README.md"):
        texte = lire(page)
        for cle in ("melange3", "questions"):
            for m in (tracer.cer(s[cle]["cer"]["valeur"]),
                      tracer.pourcent(s[cle]["wer"]["valeur"]).replace(INSECABLE, " "),
                      tracer.pourcent(s[cle]["sa"]["valeur"]).replace(INSECABLE, " ")):
                assert m in texte, (page, cle, m)
        # Le modele servi est questions, et chaque page le dit.
        assert "`questions`" in texte and "servi" in texte, page


def test_chaque_citation_a_sa_reference_et_inversement():
    cles = set(re.findall(r"^@\w+\{([^,\s]+),", lire("references.bib"), re.M))
    citees = set()
    for page in ("article.md", "project/etat-de-lart.md"):
        texte = lire(page)
        assert "```{footbibliography}" in texte, page
        for groupe in re.findall(r"\{footcite:p\}`([^`]+)`", texte):
            citees |= set(groupe.split(","))
    assert citees == cles


def test_chaque_reference_a_un_lien():
    entrees = re.split(r"^@", lire("references.bib"), flags=re.M)[1:]
    assert len(entrees) >= 20
    sans = [e.split(",")[0] for e in entrees
            if not re.search(r"^\s*(url = \{https://|doi = \{10\.)", e, re.M)]
    assert sans == []


@pytest.mark.parametrize("avant, apres", [
    ("186 861 paires", f"186{FINE}861{INSECABLE}paires"),
    ("32,2 % ; « oui »", f"32,2{INSECABLE}%{FINE}; «{INSECABLE}oui{INSECABLE}»"),
    ("ع, puis ح", f"ع{GAUCHE_DROITE}, puis ح"),
    ("إلا → إيلا", f"إلا{GAUCHE_DROITE} → إيلا"),
    ("شريت 3 طوموبيلات", "شريت 3 طوموبيلات"),
    ("garder l\u201d", "garder l\u2019"),
    ("le mot \u201cal\u201d", "le mot \u201cal\u201d"),
])
def test_typographie(avant, apres):
    assert typographier(avant) == apres


def test_la_typographie_ne_change_aucun_caractere_visible():
    def visible(texte):
        return (texte.replace(INSECABLE, " ").replace(FINE, " ")
                .replace(GAUCHE_DROITE, ""))

    for page in DOCS.rglob("*.md"):
        texte = page.read_text(encoding="utf-8")
        assert visible(typographier(texte)) == visible(texte), page
