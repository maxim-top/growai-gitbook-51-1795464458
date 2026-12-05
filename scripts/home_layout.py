"""Lay out the native GitBook introduction and link to the site's core fact sections."""
from html import escape
import posixpath
import re
from urllib.parse import quote


INTRO = re.compile(
    r'(<section\b[^>]*\bclass="[^"]*\bmarkdown-section\b[^"]*"[^>]*>\s*)'
    r'(<h1\b[^>]*>.*?</h1>(?:\s*<p\b[^>]*>.*?</p>){0,2})',
    re.DOTALL,
)
CORE_SECTIONS = {'wiki': 'book', 'qa': 'comments-o', 'news': 'newspaper-o'}


def decorate_home(page, path, sections, nav_label):
    by_directory = {section.path.parent.name: section for section in sections}
    links = []
    for directory, icon in CORE_SECTIONS.items():
        section = by_directory.get(directory)
        if section:
            url = quote(posixpath.relpath(section.path.parent, path.parent)) + '/'
            links.append(f'<a class="kb-map-node" href="{url}" target="_self">'
                         f'<i class="fa fa-{icon}" aria-hidden="true"></i>{escape(section.title)}</a>')
    graphic = ''
    if links:
        graphic = (f'<nav class="kb-map" aria-label="{escape(nav_label)}">'
                   '<div class="kb-volume" aria-hidden="true">'
                   '<span class="kb-sheet kb-sheet-bottom"></span><span class="kb-sheet kb-sheet-middle"></span>'
                   '<span class="kb-sheet kb-sheet-cover"><i></i><b></b><em></em></span></div>'
                   f'<div class="kb-map-links">{"".join(links)}</div></nav>')

    return INTRO.sub(lambda m: m[1] + '<div class="kb-hero"><div class="kb-hero-copy">'
                     + m[2] + '</div>' + graphic + '</div>', page, count=1)
