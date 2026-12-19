"""Проверка состава выпуска GitHub Pages и страницы оплаты."""
import json
import re
import shutil
import subprocess
import sys
import unittest
from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urldefrag, urljoin, urlparse
from xml.etree import ElementTree

from tools.build_public import ROOT, build, public_files
from tools.check_publication import local_target, read, validate


class PublicSiteTests(unittest.TestCase):
    def test_published_pages_match_sitemap_and_known_exceptions(self):
        domain = (ROOT / 'CNAME').read_text(encoding='utf-8').strip()
        self.assertEqual(domain, 'yanaprobeg.ru')
        paths = set()
        for loc in ElementTree.parse(ROOT / 'sitemap.xml').iterfind('.//{*}loc'):
            url = urlparse(loc.text)
            self.assertEqual((url.scheme, url.netloc), ('https', domain))
            path = url.path.lstrip('/')
            if not path or path.endswith('/'):
                path += 'index.html'
            self.assertNotIn(path, paths)
            paths.add(path)
        private = {'4-lapy/thanks.html', '4-lapy/consent.html', '4-lapy/privacy.html',
                   '4-lapy/rules.html', '404.html', 'blog.html'}
        self.assertTrue(paths.isdisjoint(private))
        self.assertEqual(paths | private, {p.as_posix() for p in public_files() if p.suffix == '.html'})

    def test_blog_uses_directory_canonical_url(self):
        domain = 'https://yanaprobeg.ru'
        target = '/blog/'
        canonical = domain + target
        aliases = {'/blog', '/blog.html', '/blog/index.html'}
        pages = {loc.text for loc in ElementTree.parse(ROOT / 'sitemap.xml').iterfind('.//{*}loc')}
        self.assertIn(canonical, pages)
        self.assertTrue(pages.isdisjoint(domain + alias for alias in aliases))
        redirect = read(ROOT / 'blog.html')
        self.assertEqual([canonical], [node.attrs.get('href') for node in redirect.find('link', rel='canonical')])
        self.assertEqual(['0; url=' + target], [node.attrs.get('content') for node in redirect.find(
            'meta', **{'http-equiv': 'refresh'})])
        self.assertEqual([target], [node.attrs.get('href') for node in redirect.find('a')])
        self.assertFalse(redirect.find('main') or redirect.find('script'))
        blog = read(ROOT / 'blog/index.html')
        self.assertEqual([canonical], [node.attrs.get('href') for node in blog.find('link', rel='canonical')])
        self.assertEqual([canonical], [node.attrs.get('content') for node in blog.find('meta', property='og:url')])
        self.assertFalse(blog.find('meta', **{'http-equiv': 'refresh'}))
        links = 0
        for path in public_files():
            if path.suffix != '.html' or path.as_posix() == 'blog.html':
                continue
            with self.subTest(page=path):
                for node in read(ROOT / path).find('a'):
                    href = node.attrs.get('href', '')
                    if not href or href.startswith('#'):
                        continue
                    page = target if path.as_posix() == 'blog/index.html' else '/' + path.as_posix()
                    url = urlparse(urljoin(domain + page, href))
                    if url.netloc == 'yanaprobeg.ru' and url.path in aliases | {target}:
                        self.assertEqual(url.path, target, href)
                        links += 1
        self.assertGreater(links, 0)

    def test_blog_feed_resources_resolve_after_move(self):
        domain = 'https://yanaprobeg.ru'
        published = {p.as_posix() for p in public_files()}
        feed = read(ROOT / 'blog/index.html')
        for document_url in (domain + '/blog/', domain + '/blog/index.html'):
            for node in feed.walk():
                for attr in ('src', 'href'):
                    href = node.attrs.get(attr)
                    if not href:
                        continue
                    url = urlparse(urljoin(document_url, href))
                    if url.netloc != 'yanaprobeg.ru':
                        continue
                    path = url.path.lstrip('/')
                    if not path or path.endswith('/'):
                        path += 'index.html'
                    with self.subTest(page=document_url, href=href):
                        self.assertIn(path, published)

    def test_blog_navigation_links_to_coach_page(self):
        target = '/trener-po-begu/'
        pages = sorted((ROOT / 'blog').glob('*.html'))
        self.assertTrue((ROOT / target.lstrip('/') / 'index.html').is_file())
        for path in pages:
            with self.subTest(page=path.relative_to(ROOT)):
                doc = read(path)
                for tag, attrs in (('nav', {}), ('div', {'id': 'mobileMenu'}), ('footer', {})):
                    blocks = doc.find(tag, **attrs)
                    self.assertEqual(len(blocks), 1)
                    hrefs = [node.attrs.get('href') for node in blocks[0].find('a')]
                    self.assertEqual(1, hrefs.count(target))
                    self.assertFalse(any(href and href.endswith('#yana') for href in hrefs))

    def add_next_article(self, checkout):
        # Use the same article source and publishing steps as SITE-README.md.
        template = Path('blog/beg-v-mezhsezone-krym.html')
        article = Path('blog/proverka-obshchego-menyu.html')
        feed = checkout / 'blog/index.html'
        first_card = read(feed, checkout).find('div', id='blog-posts')[0].find('article', cls='post-card')[0]
        latest = local_target(checkout, feed, first_card.find('a')[0].attrs['href'])
        self.assertIsNotNone(latest)
        latest_date = read(latest, checkout).find('time', itemprop='datePublished')[0].attrs['datetime']
        new_date = (date.fromisoformat(latest_date) + timedelta(days=1)).isoformat()

        self.assertFalse((checkout / article).exists())
        original = (checkout / template).read_text(encoding='utf-8')
        original_date = read(checkout / template, checkout).find(
            'time', itemprop='datePublished')[0].attrs['datetime']
        (checkout / article).write_text(
            original.replace(template.as_posix(), article.as_posix()).replace(original_date, new_date),
            encoding='utf-8')

        for path, section, heading in ((feed, 'id="blog-posts"', 'h2'),
                                       (checkout / 'index.html', 'id="blog"', 'h3')):
            html = path.read_text(encoding='utf-8')
            pos = html.index(section)
            cards = list(re.compile(r'<article class="post-card">.*?</article>', re.S).finditer(html, pos))
            if path != feed:
                last = cards[5]
                html = html[:last.start()] + html[last.end():]
            card = (f'<article class="post-card"><a href="/{article.as_posix()}">'
                    f'<img src="/assets/blog/beg-v-mezhsezone-krym.jpg" alt="Обложка">\n'
                    f'<{heading}>Проверочная статья</{heading}></a></article>\n')
            html = html[:cards[0].start()] + card + html[cards[0].start():]
            path.write_text(html, encoding='utf-8')

        sitemap = checkout / 'sitemap.xml'
        html = sitemap.read_text(encoding='utf-8')
        sitemap.write_text(html.replace(
            '</urlset>', f'<url><loc>https://yanaprobeg.ru/{article.as_posix()}</loc></url>\n</urlset>'),
            encoding='utf-8')
        return article

    def test_one_shared_edit_reaches_every_published_club_page(self):
        with TemporaryDirectory() as temp:
            checkout = Path(temp) / 'source'
            shutil.copytree(ROOT, checkout, ignore=shutil.ignore_patterns('.git', '__pycache__'))
            article = self.add_next_article(checkout)
            source = checkout / 'data/site-chrome.tmpl'
            old = source.read_text(encoding='utf-8')
            blog_tag = re.compile(r'(<a href="/blog/">)([^<]+)(</a>)')
            blog_label = blog_tag.search(old)[2] + ' (проверка меню)'
            changed = blog_tag.sub(lambda m: f'{m[1]}{blog_label}{m[3]}', old)
            contacts = re.compile(r'(<!-- part:contacts -->\n[^\n]+\n)([^\n]+)\n([^\n]+)')
            old_phone, old_phone_label = contacts.search(old).groups()[1:]
            phone = '+70000000000' if old_phone != '+70000000000' else '+71111111111'
            phone_label = old_phone_label + ' (проверка телефона)'
            changed = contacts.sub(lambda m: f'{m[1]}{phone}\n{phone_label}', changed, count=1)
            changed = re.sub(r'(<div class="footer-copy">\s*<span>[^<]+)(</span>)',
                             r'\1 (проверка подвала)\2', changed, count=1)
            source.write_text(changed, encoding='utf-8')
            self.assertEqual(validate(checkout), [])
            checked = subprocess.run(
                [sys.executable, '-X', 'utf8', 'tools/check_schedule.py'],
                cwd=checkout, capture_output=True, text=True)
            self.assertEqual(checked.returncode, 0, checked.stdout + checked.stderr)
            dest = Path(temp) / 'public'
            build(dest, checkout)
            expected_pages = {path for path in public_files(checkout) if path.suffix == '.html'}
            self.assertEqual(expected_pages, {path.relative_to(dest) for path in dest.rglob('*.html')})
            exceptions = {path for path in expected_pages if path.parts[0] == '4-lapy'}
            exceptions.update({Path('404.html'), Path('blog.html')})
            self.assertIn(article, expected_pages - exceptions)
            for path in sorted(expected_pages):
                with self.subTest(page=path):
                    raw = (dest / path).read_bytes()
                    self.assertNotIn(b'site-chrome:', raw)
                    if path in exceptions:
                        self.assertEqual(raw, (ROOT / path).read_bytes())
                        continue
                    self.assertEqual((checkout / path).read_bytes().count(b'<!-- site-chrome:'), 3)
                    doc = read(dest / path)
                    styles = [link.attrs['href'] for link in doc.find('link', rel='stylesheet')]
                    self.assertEqual(1, sum(href.endswith('/club-phone.css') for href in styles))
                    for tag, attrs in (('nav', {}), ('div', {'id': 'mobileMenu'}), ('footer', {})):
                        block, = doc.find(tag, **attrs)
                        links = block.find('a')
                        self.assertEqual([blog_label], [link.text() for link in links
                                                        if link.attrs.get('href') == '/blog/'])
                        event_links = [link for link in links if link.attrs.get('href') == '/4-lapy/']
                        self.assertEqual(len(event_links), int(tag != 'footer'))
                        for link in event_links:
                            self.assertNotIn('class', link.attrs)
                    footer, = doc.find('footer')
                    self.assertEqual([phone_label], [link.text() for link in footer.find('a', href='tel:' + phone)])
                    copyright, = footer.find('div', cls='footer-copy')
                    if path.name == 'dlitelnaya-probezhka.html':
                        self.assertIn('info@yanaprobeg.ru', footer.text())
                        self.assertIn('18+', footer.text())
                        self.assertNotIn('(проверка подвала)', copyright.text())
                    else:
                        self.assertIn('(проверка подвала)', copyright.text())
                    self.assertEqual(len(doc.find('button', id='openCookiePrefs')), 1)

    def test_shared_menu_and_footer_layout_has_one_stylesheet(self):
        for path in public_files():
            if path.suffix != '.html':
                continue
            source = (ROOT / path).read_text(encoding='utf-8')
            if '<!-- site-chrome:nav -->' not in source:
                continue
            with self.subTest(page=path):
                self.assertEqual(1, source.count('club-phone.css'))
                inline_styles = '\n'.join(re.findall(r'<style[^>]*>(.*?)</style>', source, re.S))
                self.assertNotRegex(inline_styles, r'(?:\.nav-links|\.mobile-menu|\.footer-top)\s*\{')
                self.assertNotIn('<!-- site-chrome:mobile-arrow -->', source)

    def test_payment_page_keeps_noindex(self):
        html = (ROOT / '4-lapy/thanks.html').read_text(encoding='utf-8')
        self.assertIn('<meta name="robots" content="noindex, follow">', html.split('</head>')[0])
        robots = (ROOT / 'robots.txt').read_text(encoding='utf-8').lower()
        self.assertNotIn('disallow: /4-lapy', robots)

    def test_build_only_contains_public_files(self):
        with TemporaryDirectory() as temp:
            dest = Path(temp) / 'public'
            count = build(dest)
            files = {f.relative_to(dest) for f in dest.rglob('*') if f.is_file()}
            self.assertEqual(len(files), count)
            for filename in ['template.html', 'SITE-README.md', 'tools/preflight.py',
                             'netlify.toml', '.github/workflows/publish-site.yml', '.git/config',
                             'data/site-chrome.tmpl']:
                self.assertNotIn(Path(filename), files)
            for filename in ['assets/consent.js', 'assets/4-lapy/app.js', '4-lapy/thanks.html',
                             'CNAME', 'sitemap.xml', 'robots.txt', 'llms.txt', '.nojekyll']:
                self.assertEqual((ROOT / filename).read_bytes(), (dest / filename).read_bytes())
            with self.assertRaises(FileExistsError):
                build(dest)

    def test_llms_guide_links_to_public_content(self):
        guide = (ROOT / 'llms.txt').read_text(encoding='utf-8')
        home = (ROOT / 'index.html').read_text(encoding='utf-8')
        self.assertIn('<link rel="describedby" href="https://yanaprobeg.ru/llms.txt" />', home.split('</head>')[0])
        self.assertRegex(guide, r'^# [^\n]+\n\n> \S')
        self.assertEqual(len(re.findall(r'^# ', guide, re.MULTILINE)), 1)
        pages = {loc.text for loc in ElementTree.parse(ROOT / 'sitemap.xml').iterfind('.//{*}loc')}
        links = re.findall(r'^- \[[^\]]+\]\(([^)]+)\)', guide, re.MULTILINE)
        self.assertTrue(links)
        self.assertEqual(len(links), len(re.findall(r'^- ', guide, re.MULTILINE)))
        self.assertEqual(len(links), len(set(links)))
        for link in links:
            with self.subTest(link=link):
                page, fragment = urldefrag(link)
                self.assertIn(page, pages)
                if fragment:
                    path = urlparse(page).path.lstrip('/')
                    if not path or path.endswith('/'):
                        path += 'index.html'
                    self.assertIn(f'id="{fragment}"', (ROOT / path).read_text(encoding='utf-8'))

    def test_llms_schedule_and_prices_match_site(self):
        guide = (ROOT / 'llms.txt').read_text(encoding='utf-8')
        run = json.loads((ROOT / 'data/schedule.json').read_text(encoding='utf-8'))['free_run']
        self.assertIn(f"{run['time']} {run['meeting_point']}", guide)
        home = (ROOT / 'index.html').read_text(encoding='utf-8')
        prices = re.findall(r'class="p-amount">([\d ]+) <small>₽', home)
        self.assertEqual(prices, ['0', *re.findall(r'(\d[\d ]*) ₽', guide)])

    def test_output_must_be_outside_checkout(self):
        with self.assertRaises(ValueError):
            build(ROOT / 'public')
