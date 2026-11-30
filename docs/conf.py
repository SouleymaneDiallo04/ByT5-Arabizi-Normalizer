"""Configuration Sphinx pour la documentation de ByT5-Arabizi-Normalizer."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "_ext"))

project = "ByT5-Arabizi-Normalizer"
author = "Hinimdou Morsia Guitdam, Souleymane Diallo"
copyright = f"2026, {author}"
release = "0.1.0"

language = "fr"
# Complète en français les libellés du thème, que Sphinx ne traduit pas.
locale_dirs = ["locales/"]

extensions = [
    "myst_parser",
    "sphinx.ext.mathjax",
    "sphinx_copybutton",
    "sphinx_design",
    "sphinxcontrib.bibtex",
    # Diagrammes d'architecture en Mermaid, demandés par les directives du
    # projet ; rendus dans le navigateur, sans outil à installer.
    "sphinxcontrib.mermaid",
    # Figures HTML numérotées et bibliographie en français (docs/_ext).
    "rendu",
]

myst_enable_extensions = [
    "amsmath",
    "attrs_block",
    "attrs_inline",
    "colon_fence",
    "deflist",
    "dollarmath",
    "tasklist",
]

source_suffix = {".md": "markdown"}
exclude_patterns = ["_build", "Thumbs.db", ".DS_Store"]

# Figures, tableaux et équations numérotés, cités par {numref} et {eq}.
numfig = True
numfig_secnum_depth = 0
numfig_format = {"figure": "Figure %s", "table": "Tableau %s",
                 "code-block": "Extrait %s", "section": "Section %s"}
math_numfig = False

bibtex_bibfiles = ["references.bib"]
bibtex_default_style = "francais"
bibtex_reference_style = "label"

# Par défaut, Mermaid nomme ses diagrammes d'après l'heure, en millisecondes. Deux
# diagrammes dessinés dans la même milliseconde se superposent.
mermaid_init_config = {"startOnLoad": False, "deterministicIds": True}
# Sa hauteur naturelle pour chaque diagramme, au lieu de 500 px pour tous.
mermaid_height = "auto"

# Thème
html_theme = "furo"
html_title = "ByT5-Arabizi-Normalizer"
html_static_path = ["_static"]
html_show_sphinx = False
html_css_files = ["css/theme.css"]
html_js_files = [("js/bulles.js", {"defer": "defer"})]
html_theme_options = {
    "source_repository": "https://github.com/SouleymaneDiallo04/ByT5-Arabizi-Normalizer/",
    "source_branch": "main",
    "source_directory": "docs/",
    "light_css_variables": {
        "font-stack": "'Plex Sans', 'Plex Arabe', system-ui, sans-serif",
        "font-stack--monospace": "'Plex Mono', 'Plex Arabe', ui-monospace, monospace",
        "font-stack--headings": "'Plex Sans', 'Plex Arabe', system-ui, sans-serif",
        "color-foreground-primary": "#10203A",
        "color-foreground-secondary": "#44546B",
        "color-foreground-muted": "#5C6B80",
        "color-background-secondary": "#F3F6FA",
        "color-background-hover": "#E6EDF6",
        "color-background-border": "#D8E0EA",
        "color-brand-primary": "#174A8B",
        "color-brand-content": "#174A8B",
        "color-brand-visited": "#174A8B",
        "color-highlight-on-target": "#FFF4DB",
    },
    "dark_css_variables": {
        "color-foreground-primary": "#E6ECF5",
        "color-foreground-secondary": "#B4C0D0",
        "color-foreground-muted": "#93A1B5",
        "color-background-primary": "#101B2D",
        "color-background-secondary": "#0C1524",
        "color-background-hover": "#1A2940",
        "color-background-border": "#2A3B55",
        "color-brand-primary": "#8BBBF2",
        "color-brand-content": "#8BBBF2",
        "color-brand-visited": "#8BBBF2",
        "color-highlight-on-target": "#3A3013",
    },
}
