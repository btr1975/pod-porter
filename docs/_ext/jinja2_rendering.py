"""
Sphinx extension to render Jinja2 in .rst files.

This will render Jinja2 BEFORE .rst files are parsed.
"""
from sphinx.application import Sphinx


def jinja2_rendering(app: Sphinx, docname: str, source: list) -> None:
    """Render Jinja2 in .rst files before the Sphinx magic.
    THIS ONLY WORKS IN HTML RENDERING

    :param app: Sphinx application context
    :param docname: Name of the document being rendered
    :param source: Source of the document being rendered

    :returns: Nothing; it renders the source document in place
    """
    if app.builder.format != 'html':
        return

    source_file = source[0]
    rendered = app.builder.templates.render_string(source_file, app.config.html_context)
    source[0] = rendered


def setup(app: Sphinx) -> None:
    """Setup the Jinja2 rendering extension.

    :param app: Sphinx application context

    :returns: Nothing; it registers the source-read handler
    """
    app.connect('source-read', jinja2_rendering)
