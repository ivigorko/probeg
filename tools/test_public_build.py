"""Проверка состава выпуска GitHub Pages и страницы оплаты."""
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlparse
from xml.etree import ElementTree

from tools.build_public import ROOT, build, public_files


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
                   '4-lapy/rules.html', '404.html'}
        self.assertTrue(paths.isdisjoint(private))
        self.assertEqual(paths | private, {p.as_posix() for p in public_files() if p.suffix == '.html'})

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
                             'CNAME', 'sitemap.xml', 'robots.txt', '.nojekyll']:
                self.assertEqual((ROOT / filename).read_bytes(), (dest / filename).read_bytes())
            with self.assertRaises(FileExistsError):
                build(dest)

    def test_output_must_be_outside_checkout(self):
        with self.assertRaises(ValueError):
            build(ROOT / 'public')
