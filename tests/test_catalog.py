from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from catalog import prepare_catalog, translated_page


class CatalogTest(unittest.TestCase):
    def test_pagination_uses_editor_order_and_preserves_existing_articles(self):
        with TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            (root / 'wiki').mkdir()
            (root / '_ontology').mkdir()
            (root / '_ontology/private.md').write_text('# Internal')
            (root / 'SUMMARY.md').write_text(
                '# Contents\n\n- [Home](README.md)\n- [Wiki](wiki/README.md)\n'
                '  - [Chosen title](wiki/z.md)\n')
            (root / 'README.md').write_text('# Home\n')
            (root / 'wiki/README.md').write_text('# Wiki\n\nEditor introduction.\n')
            for name in ['z', 'page-2', 'a', 'b', 'c', 'd', 'e']:
                (root / 'wiki' / (name + '.md')).write_text('# Title\n\nA & B < C.\n')
            source = [p.relative_to(root) for p in root.rglob('*.md')]
            sections = prepare_catalog(root, source, 'en')
            self.assertEqual([s.title for s in sections], ['Wiki'])
            self.assertNotIn('Internal', (root / 'README.md').read_text())
            first = (root / 'wiki/README.md').read_text()
            self.assertIn('Editor introduction.', first)
            self.assertLess(first.index('Chosen title'), first.index('href="a.md"'))
            self.assertEqual(first.count('class="kb-card"'), 6)
            self.assertIn('A &amp; B &lt; C.', first)
            self.assertIn('href="index-page-2.md"', first)
            second = (root / 'wiki/index-page-2.md').read_text()
            self.assertIn('href="page-2.md"', second)
            self.assertIn('rel="prev" href="README.md"', second)
            self.assertIn('wiki/index-page-2.md', (root / 'SUMMARY.md').read_text())

    def test_switch_uses_nearest_translated_section(self):
        with TemporaryDirectory() as temp:
            native = Path(temp)
            (native / 'en/wiki').mkdir(parents=True)
            (native / 'en/wiki/index.html').touch()
            (native / 'en/index.html').touch()
            self.assertEqual(translated_page(native, 'en', Path('wiki/deep/missing.html')), Path('en/wiki/index.html'))
            self.assertEqual(translated_page(native, 'en', Path('other/missing.html')), Path('en/index.html'))

    def test_home_uses_only_available_fact_sections_and_preserves_editor_copy(self):
        from catalog import Article
        from home_layout import decorate_home

        intro = '<h1>Our guide</h1><p>Product facts</p><p><a href="start.html">Start</a></p>'
        listing = '<div class="kb-list">More documents</div>'
        page = '<section class="normal markdown-section">' + intro + listing + '</section>'
        sections = [Article(Path('wiki/README.md'), 'Facts & sources', '')]

        rendered = decorate_home(page, Path('index.html'), sections, 'Browse')
        self.assertIn(intro + '</div>', rendered)
        self.assertIn('class="kb-map-node" href="wiki/"', rendered)
        self.assertIn('Facts &amp; sources', rendered)
        self.assertNotIn('href="news/"', rendered)
        self.assertIn('</nav></div>' + listing, rendered)
