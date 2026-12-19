"""Проверка состава выпуска GitHub Pages и страницы оплаты."""
import json
import re
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urldefrag, urljoin, urlparse
from xml.etree import ElementTree

from tools.build_public import ROOT, build, public_files
from tools.check_publication import read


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
                    self.assertEqual([target], [node.attrs.get('href') for node in blocks[0].find('a')
                                                if node.text() == 'Тренер'])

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
                             'netlify.toml', '.github/workflows/publish-site.yml', '.git/config']:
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
