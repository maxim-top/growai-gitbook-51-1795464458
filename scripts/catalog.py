"""Build directory indexes in GitBook's disposable source tree, then decorate its HTML."""
from collections import defaultdict
from dataclasses import dataclass
from html import escape
import json
from pathlib import Path
import posixpath
import re
from typing import NamedTuple
from urllib.parse import quote, unquote, urlsplit

from home_layout import decorate_home

PAGE_SIZE = 6


class Labels(NamedTuple):
    explore: str
    articles: str
    previous: str
    next: str
    language: str
    share: str
    copied: str
    copy_link: str
    home: str


# UI copy only. Section names and article text always come from the current book.
LABELS = {
    'zh-hans': Labels('浏览知识库', '本栏目文章', '上一页', '下一页', '语言', '分享', '链接已复制', '复制页面链接', '首页'),
    'zh-hant': Labels('瀏覽知識庫', '本欄目文章', '上一頁', '下一頁', '語言', '分享', '已複製連結', '複製頁面連結', '首頁'),
    'en': Labels('Explore the knowledge base', 'In this section', 'Previous', 'Next', 'Language', 'Share', 'Link copied', 'Copy page link', 'Home'),
    'ja': Labels('ナレッジベースを探す', 'このセクションの記事', '前へ', '次へ', '言語', '共有', 'リンクをコピーしました', 'ページのリンクをコピー', 'ホーム'),
}
class AppearanceLabels(NamedTuple):
    title: str
    system: str
    light: str
    dark: str


APPEARANCE = {
    'zh-hans': AppearanceLabels('外观', '跟随系统', '明亮', '黑暗'),
    'zh-hant': AppearanceLabels('外觀', '跟隨系統', '明亮', '深色'),
    'en': AppearanceLabels('Appearance', 'System', 'Light', 'Dark'),
    'ja': AppearanceLabels('外観', 'システム設定', 'ライト', 'ダーク'),
}


ENTRY = re.compile(r'^\s*(?:[-*+]|\d+[.)])\s+\[([^\n]*)\]\((?:<([^>]+)>|(.+?))(?:\s+["\'][^"\']*["\'])?\)\s*$')
RESERVED = {'assets', 'gitbook', 'node_modules'}
LANGUAGE_SELECT_SCRIPT = re.compile(
    r'<script src="(?:/|(?:\.{1,2}/)*)gitbook/gitbook-plugin-versions-select/plugin\.js"></script>'
)


@dataclass
class Article:
    path: Path
    title: str
    excerpt: str


def page_path(path):
    return path.with_name('index.html') if path.name.lower() == 'readme.md' else path.with_suffix('.html')


def href(current, target):
    relative = posixpath.relpath(target, current.parent)
    if target.name == 'index.html':
        relative = relative[:-len('index.html')] or './'
    return quote(relative, safe='/.')


def article_info(path):
    text = path.read_text(encoding='utf-8').strip()
    # Editors can supply an explicit description using GitBook front matter.
    description = ''
    front = re.match(r'^---\n(.*?)\n---(?:\n|$)', text, re.S)
    if front:
        field = re.search(r'^description:[ \t]*([^\n]+)', front[1], re.M)
        if field and field[1].strip() not in ('|', '>', '|-', '>-'):
            description = field[1].strip().strip('"\'')
        text = text[front.end():]
    heading = re.search(r'^#\s+(.+)', text, re.M)
    title = heading[1].strip() if heading else path.stem
    if not description:
        for para in re.split(r'\n\s*\n', re.sub(r'```.*?```|<!--.*?-->', '', text, flags=re.S)):
            lines = [s.strip() for s in para.splitlines() if s.strip() and not s.startswith(('#', '<', '![', '|'))]
            if lines:
                description = ' '.join(lines)
                break
    plain = re.sub(r'!?\[([^\]]*)\]\([^)]*\)', r'\1', description)
    plain = re.sub(r'<[^>]+>|[`*_]', '', plain).strip(' >')
    return title, plain[:217].rstrip() + '…' if len(plain) > 220 else plain


def listed_pages(summary):
    for line in summary.splitlines():
        match = ENTRY.match(line)
        if not match:
            continue
        url = urlsplit(match[2] or match[3])
        path = Path(unquote(url.path))
        if not (url.netloc or url.scheme or url.fragment or path.is_absolute() or '..' in path.parts):
            yield path, match[1]


def index_cards(current, articles, pages, number, labels, at_home):
    # Let GitBook resolve source links, including its trailing slash for READMEs.
    def source_href(target):
        return quote(posixpath.relpath(target, current.parent))

    cards = []
    for article in articles:
        slug = ''
        if article.path.name == 'README.md':
            slug = f'<small>{escape(article.path.parent.name)}/</small>'
        cards.append(f'<a class="kb-card" target="_self" href="{source_href(article.path)}">'
                     f'{slug}<strong>{escape(article.title)}</strong>'
                     f'<span>{escape(article.excerpt)}</span></a>')
    pager = ''
    if len(pages) > 1:
        prev = f'<a target="_self" rel="prev" href="{source_href(pages[number-1])}">← {labels.previous}</a>' if number else ''
        nxt = f'<a target="_self" rel="next" href="{source_href(pages[number+1])}">{labels.next} →</a>' if number + 1 < len(pages) else ''
        pager = f'<nav class="kb-pager">{prev}<span>{number+1} / {len(pages)}</span>{nxt}</nav>'
    return (f'<div class="kb-list"><h2>{labels.explore if at_home else labels.articles}</h2>'
            f'<div class="kb-grid">{"".join(cards)}</div>{pager}</div>')


def prepare_catalog(folder, files, language):
    summary = folder / 'SUMMARY.md'
    if summary.resolve() != summary or folder.resolve() != folder:
        raise ValueError(f'Symlink in language source: {folder}')
    ordered = dict(listed_pages(summary.read_text()))
    paths = {p for p in files if p.suffix.lower() == '.md'
             and p.name.upper() not in {'SUMMARY.MD', 'LANGS.MD', 'GLOSSARY.MD'}
             and all(part not in RESERVED and not part.startswith(('.', '_')) for part in p.parts)}
    if any((folder / path).resolve() != folder / path for path in paths):
        raise ValueError(f'Symlink in catalog sources: {folder.name}')
    # A directory with articles can also be published before an editor gives it a README.
    for directory in {d for p in paths for d in p.parents if d != Path('.')}:
        index = directory / 'README.md'
        if index not in paths and not (folder / index).exists() and not (folder / index).is_symlink():
            (folder / index).write_text('# ' + directory.name + '\n')
            paths.add(index)
    indexes, groups, extra = {}, defaultdict(list), []
    for path in dict.fromkeys([*ordered, *sorted(paths)]):
        if path not in paths:
            continue
        title, excerpt = article_info(folder / path)
        article = Article(path, ordered.get(path) or title, excerpt)
        if path not in ordered:
            extra.append((path, article.title))
        if path.name == 'README.md':
            indexes[path.parent] = article
            if path.parent != Path('.'):
                groups[path.parent.parent].append(article)
        else:
            groups[path.parent].append(article)
    labels = LABELS.get(language, LABELS['en'])
    for directory, entries in groups.items():
        if directory not in indexes:
            continue
        landing = indexes[directory]
        pages = [landing.path]
        for i in range(1, (len(entries)-1)//PAGE_SIZE + 1):
            candidate = directory / f'page-{i+1}.md'
            while any((folder / p).exists() or (folder / p).is_symlink()
                      for p in (candidate, candidate.with_suffix('.html'))):
                candidate = candidate.with_name('index-' + candidate.name)
            pages.append(candidate)
        for number, current in enumerate(pages):
            fragment = index_cards(current, entries[number*PAGE_SIZE:(number+1)*PAGE_SIZE], pages, number, labels, directory == Path('.'))
            if number:
                title = f'{landing.title} · {number+1}'
                (folder / current).write_text(f'# {title}\n\n{fragment}\n')
                extra.append((current, title))
            else:
                with (folder / landing.path).open('a') as output:
                    output.write('\n\n' + fragment + '\n')
    if extra:
        with summary.open('a') as output:
            for path, title in extra:
                output.write(f'\n* [{title}]({quote(path.as_posix())})\n')
    return [a for a in groups[Path('.')] if a.path.name == 'README.md']


def translated_page(native, language, path):
    for possible in [path, *(parent / 'index.html' for parent in path.parents)]:
        target = Path(language) / possible
        if (native / target).is_file():
            return target
    raise ValueError(f'Missing language homepage: {language}')


def icon(name, extra=''):
    return f'<i class="fa fa-{name}{extra}" aria-hidden="true"></i>'


def language_control(current, code, names, catalogs, native, path, labels):
    if len(catalogs) == 1:
        return ''
    links = []
    for other in catalogs:
        active = ' aria-current="true"' if code == other else ''
        link = href(current, translated_page(native, other, path))
        links.append(f'<a class="kb-option" lang="{other}" hreflang="{other}" href="{link}"{active}>'
                     f'{escape(names[other])}</a>')
    name = escape(names[code])
    return (f'<details class="kb-langs"><summary class="kb-trigger" aria-label="{labels.language} · {name}">'
            f'{icon("globe")}<span class="kb-trigger-text">{name}</span>{icon("angle-down")}</summary>'
            f'<nav class="kb-menu" aria-label="{labels.language}">{"".join(links)}</nav></details>')


def appearance_control(code):
    labels = APPEARANCE.get(code, APPEARANCE['en'])
    options = []
    for mode, symbol in (('system', 'desktop'), ('light', 'sun-o'), ('dark', 'moon-o')):
        selected = 'true' if mode == 'system' else 'false'
        options.append(f'<button type="button" class="kb-option" data-kb-mode="{mode}" aria-pressed="{selected}">'
                       f'{icon(symbol)}<span>{getattr(labels, mode)}</span></button>')
    return (f'<details class="kb-theme"><summary class="kb-trigger" data-label="{labels.title}" '
            f'aria-label="{labels.title}" title="{labels.title}">{icon("desktop", " kb-theme-icon")}</summary>'
            f'<div class="kb-menu" role="group" aria-label="{labels.title}">{"".join(options)}</div></details>')


def footer_repository(page, repo):
    if not repo:
        return page
    github = (f'<a class="kb-github" href="{escape(repo)}" target="_blank" rel="noopener noreferrer">'
              f'{icon("github")} GitHub</a>')
    boundary = '</span><span class="footer-modification">'
    if boundary in page:
        return page.replace(boundary, ' | ' + github + boundary, 1)
    if '</footer>' in page:
        return page.replace('</footer>', github + '</footer>', 1)
    return page.replace('</section>', f'<footer class="page-footer">{github}</footer></section>', 1)


def brand_markup(native, code, path, config, logo, home):
    image = logo.get('logo') or '/assets/logo.png'
    uri = urlsplit(image)
    alt = escape(config.get('title', code))
    brand_link = escape(logo.get('url') or home)
    variant = None
    if not uri.netloc and not uri.scheme:
        local = Path(unquote(uri.path.lstrip('/')))
        dark = local.with_name(local.stem + '-dark' + local.suffix)
        if (native / code / dark).is_file():
            variant = href(path, dark)
        image = href(path, local)
    classes = 'kb-brand'
    images = f'<img class="kb-logo-light" src="{escape(image)}" alt="{alt}">'
    if variant:
        classes += ' kb-has-dark'
        images += f'<img class="kb-logo-dark" src="{variant}" alt="{alt}">'
    return f'<a class="{classes}" href="{brand_link}">{images}</a>'


def add_headers(book, native, catalogs):
    defaults = json.loads((book / 'book.json').read_text())
    for code, sections in catalogs.items():
        settings = book / code / 'book.json'
        config = json.loads(settings.read_text()) if settings.is_file() else {}
        plugins = config.get('pluginsConfig', {})
        base_plugins = defaults['pluginsConfig']
        labels = LABELS.get(code, LABELS['en'])
        versions = {**base_plugins.get('versions', {}), **plugins.get('versions', {})}
        by_path = {v['value'].strip('/'): v['text'] for v in versions.get('options', [])}
        names = {lang: by_path.get(lang, by_path.get('', lang)) for lang in catalogs}
        logo = {**base_plugins.get('logo', {}), **plugins.get('logo', {})}
        repo = plugins.get('edit-link', {}).get('base', base_plugins.get('edit-link', {}).get('base', ''))
        repo = re.split(r'/(?:blob|edit|tree)/', repo)[0]
        for document in (native / code).rglob('*.html'):
            page = document.read_text()
            anchor = '<div class="body-inner">'
            if anchor not in page:
                continue
            current = document.relative_to(native)
            path = document.relative_to(native / code)
            home = href(current, Path(code, 'index.html'))
            is_home = path == Path('index.html')
            page_type = 'listing' if 'class="kb-list"' in page else 'article'
            if is_home:
                page_type = 'home'
                page = decorate_home(page, path, sections, labels.explore)
            home_active = ' aria-current="page"' if is_home else ''
            ancestry = [f'<a href="{home}" target="_self">{labels.home}</a>']
            nav = [f'<a href="{home}"{home_active}>{labels.home}</a>']
            for section in sections:
                active = ' aria-current="location"' if path.parts[0] == section.path.parts[0] else ''
                link = href(path, page_path(section.path))
                nav.append(f'<a href="{link}"{active}>{escape(section.title)}</a>')
                if active:
                    ancestry.append(f'<a href="{link}" target="_self">{escape(section.title)}</a>')
            if page_type == 'article':
                section_tag = '<section class="normal markdown-section">'
                breadcrumb = f'<nav class="kb-breadcrumb" aria-label="{labels.explore}">{"".join(ancestry)}</nav>'
                page = page.replace(section_tag, section_tag + breadcrumb, 1)
            brand = brand_markup(native, code, path, config, logo, home)
            languages = language_control(current, code, names, catalogs, native, path, labels)
            if languages and versions.get('type') == 'languages':
                # The static chooser already has the translation URLs; the old selector
                # would request GitBook's hosted versions API on a self-hosted book.
                page = LANGUAGE_SELECT_SCRIPT.sub('', page, count=1)
            share = (f'<button type="button" class="kb-share kb-trigger" aria-label="{labels.share}" '
                     f'title="{labels.share}" data-copied="{labels.copied}" data-copy="{labels.copy_link}">'
                     f'{icon("share-alt")}<span class="kb-trigger-text" aria-live="polite">{labels.share}</span></button>')
            header = (f'<header class="kb-header" data-kb-page="{page_type}"><div class="kb-mast">{brand}'
                      f'<div class="kb-tools">{languages}{appearance_control(code)}{share}</div></div>'
                      f'<nav class="kb-nav" aria-label="{labels.explore}">{"".join(nav)}</nav></header>')
            script = href(path, Path('assets/kb-controls.js'))
            # Run before stylesheets so a returning reader gets the saved colors on first paint.
            bootstrap = f'<script src="{script}"></script>'
            charset = '<meta charset="UTF-8">'
            if charset in page:
                page = page.replace(charset, charset + bootstrap, 1)
            else:
                page = page.replace('<head>', '<head>' + bootstrap, 1)
            page = page.replace(anchor, header + anchor, 1)
            document.write_text(footer_repository(page, repo))
