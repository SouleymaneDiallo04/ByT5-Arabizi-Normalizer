"""La directive « Documentation » du cadrage, verifiee a chaque lancement des tests.

Docstrings du code livre, variables d'environnement dans le README, API decrite
dans Swagger, et diagrammes d'architecture presents.
"""

import ast
import re
from pathlib import Path

import pytest

from service.api import creer_app

RACINE = Path(__file__).resolve().parents[1]
# Tout le code Python du projet : service, interface, entrainement, donnees,
# mesures et generation de la documentation.
LIVRES = sorted(p for d in ("service", "registre", "validation", "modele", "donnees",
                            "evaluation", "docs")
                for p in (RACINE / d).rglob("*.py") if "_build" not in p.parts)


@pytest.mark.parametrize("chemin", LIVRES, ids=lambda p: p.relative_to(RACINE).as_posix())
def test_modules_classes_et_fonctions_ont_une_docstring(chemin):
    arbre = ast.parse(chemin.read_text(encoding="utf-8"))
    sans = [] if ast.get_docstring(arbre) else ["(module)"]
    sans += [f"{n.name}, ligne {n.lineno}" for n in ast.walk(arbre)
             if isinstance(n, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef))
             and not ast.get_docstring(n)]
    assert sans == []


def test_le_readme_decrit_chaque_variable_d_environnement():
    variables = set()
    for dossier in ("donnees", "modele", "service", "registre", "validation", "evaluation"):
        for chemin in (RACINE / dossier).rglob("*.py"):
            variables |= set(re.findall(
                r"environ(?:\.get|\.setdefault)?[(\[]\s*[\"'](\w+)",
                chemin.read_text(encoding="utf-8")))
    compose = (RACINE / "compose.yaml").read_text(encoding="utf-8")
    variables |= set(re.findall(r"\$\{(\w+)", compose))
    variables |= set(re.findall(r"environment:\s+(\w+)\s*$", compose, re.M))
    readme = (RACINE / "README.md").read_text(encoding="utf-8")
    tableau = readme[readme.index("## Variables d'environnement"):
                     readme.index("## Démarrage rapide")]
    assert {"DATABASE_URL", "HF_TOKEN", "REGISTRE_MOT_DE_PASSE"} <= variables
    assert {v for v in variables if f"`{v}`" not in tableau} == set()


def test_swagger_decrit_chaque_route_et_chaque_champ():
    schema = creer_app().openapi()
    routes = {(chemin, methode): route for chemin, methodes in schema["paths"].items()
              for methode, route in methodes.items()}
    assert set(routes) == {("/normaliser", "post"), ("/normaliser/lot", "post"),
                           ("/sante", "get")}
    for cle, route in routes.items():
        assert route.get("summary") and route.get("description"), cle
        contenu = route["responses"]["200"]["content"]["application/json"]["schema"]
        assert "$ref" in contenu, cle
        if cle[1] == "post":
            assert {"422", "503"} <= set(route["responses"]), cle
    for nom, objet in schema["components"]["schemas"].items():
        if "ValidationError" in nom:   # schemas d'erreur generes par FastAPI
            continue
        assert objet.get("description"), nom
        for champ, valeur in objet["properties"].items():
            assert valeur.get("description"), f"{nom}.{champ}"


def test_les_diagrammes_d_architecture_sont_dans_la_documentation():
    page = (RACINE / "docs/project/architecture.md").read_text(encoding="utf-8")
    assert page.count("```{mermaid}") >= 4
    for niveau in ("Niveau 1", "Niveau 2", "Niveau 3"):
        assert niveau in page
    assert "project/architecture" in (RACINE / "docs/index.md").read_text(encoding="utf-8")
    assert "```mermaid" in (RACINE / "README.md").read_text(encoding="utf-8")


def test_les_pages_demandees_sont_dans_le_sommaire():
    accueil = (RACINE / "docs/index.md").read_text(encoding="utf-8")
    for page in ("article", "project/etat-de-lart", "project/architecture",
                 "service/api", "project/validation-humaine"):
        assert (RACINE / "docs" / f"{page}.md").exists(), page
        assert page in accueil, page


def test_la_page_de_l_api_decrit_chaque_route_et_chaque_champ():
    page = (RACINE / "docs/service/api.md").read_text(encoding="utf-8")
    schema = creer_app().openapi()
    absents = [f"{m.upper()} {c}" for c, methodes in schema["paths"].items()
               for m in methodes if f"`{m.upper()} {c}`" not in page]
    absents += [champ for champ in schema["components"]["schemas"]["Resultat"]["properties"]
                if f"| `{champ}` |" not in page]
    assert absents == []
