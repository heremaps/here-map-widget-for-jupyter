import os
import sys

sys.path.insert(0, os.path.abspath("../../src"))

extensions = [
    "sphinx.ext.autodoc",
    "sphinx_autodoc_typehints",  # renders type hints, same as here-search-demo
]

templates_path = ["_templates"]


def setup(app):
    app.add_css_file("main_stylesheet.css")


master_doc = "index"
source_suffix = ".rst"

project = "HERE Map Widget for Jupyter"
copyright = "Copyright (C) 2019-2026 HERE Europe B.V."
author = "HERE Europe B.V."

exclude_patterns = []
highlight_language = "python"
pygments_style = "sphinx"

html_theme = "sphinx_rtd_theme"
htmlhelp_basename = "here-map-widget-for-jupyter-doc"
html_static_path = ["_static"]
