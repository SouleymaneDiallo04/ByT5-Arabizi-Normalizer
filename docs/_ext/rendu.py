"""Extensions de la documentation : figures HTML numerotees, bibliographie en francais.

    ```{graphique} /figures/fragments/systemes.html
    :name: fig-systemes

    Legende de la figure.
    ```

Le fragment est insere tel quel, pour garder les bulles et les couleurs des modes
clair et sombre. La figure est numerotee et citable par {numref}, comme une image.
"""

from pathlib import Path

from docutils import nodes
from docutils.parsers.rst import directives
from pybtex.plugin import register_plugin
from pybtex.style.formatting.unsrt import Style as StyleNumerique
from pybtex.style.template import (field, first_of, href, join, names, optional,
                                   sentence, tag, words)
from sphinx.util.docutils import SphinxDirective


class Graphique(SphinxDirective):
    """Une figure numerotee dont le contenu est un fragment HTML."""

    required_arguments = 1
    final_argument_whitespace = True
    has_content = True
    option_spec = {"name": directives.unchanged_required}

    def run(self):
        """Construit la figure, sa legende et sa cible de renvoi."""
        relatif, chemin = self.env.relfn2path(self.arguments[0])
        self.env.note_dependency(relatif)
        figure = nodes.figure(classes=["figure-donnees"])
        figure += nodes.raw("", Path(chemin).read_text(encoding="utf-8"), format="html")
        contenu = nodes.Element()
        self.state.nested_parse(self.content, self.content_offset, contenu)
        if len(contenu) != 1 or not isinstance(contenu[0], nodes.paragraph):
            raise self.error("une figure demande une legende d'un seul paragraphe")
        figure += nodes.caption("", "", *contenu[0].children)
        self.set_source_info(figure)
        self.add_name(figure)
        return [figure]


class StyleFrancais(StyleNumerique):
    """Bibliographie numerotee dans l'ordre des citations, ecrite en francais."""

    def format_names(self, role, as_sentence=True):
        """Les auteurs, le dernier introduit par « et »."""
        auteurs = names(role, sep=", ", sep2=" et ", last_sep=" et ")
        return sentence[auteurs] if as_sentence else auteurs

    def _gabarit(self, e):
        """Auteurs. Titre. Revue ou actes, pages, annee. Lien. Note."""
        return join(sep=" ")[
            self.format_names("author"),
            sentence[tag("em")[field("title", raw=True)]],
            sentence(sep=", ")[
                optional[first_of[optional[field("journal")], optional[field("booktitle")],
                                  optional[field("howpublished")]]],
                optional[words["vol.", field("volume")]],
                optional[words["p.", field("pages")]],
                field("year"),
            ],
            first_of[
                optional[sentence[href[join["https://doi.org/", field("doi", raw=True)],
                                       join["doi:", field("doi", raw=True)]]]],
                optional[sentence[href[field("url", raw=True), field("url", raw=True)]]],
                "",
            ],
            optional[sentence[field("note")]],
        ]

    get_article_template = get_inproceedings_template = _gabarit
    get_misc_template = get_techreport_template = _gabarit


register_plugin("pybtex.style.formatting", "francais", StyleFrancais)


def setup(app):
    """Declare la directive."""
    app.add_directive("graphique", Graphique)
    return {"parallel_read_safe": True, "parallel_write_safe": True}
