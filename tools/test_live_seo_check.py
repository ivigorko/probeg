import unittest
from unittest.mock import patch
from email.message import Message

if __package__:
    from . import live_seo_check as module
else:
    import live_seo_check as module

URL = 'https://yanaprobeg.ru/blog/test.html'
D = '2026-12-29'


def response(canonical=URL, noindex=False, modified=D, status=200, final=URL,
             broken=False, visible=None, meta=None):
    h = Message()
    if noindex:
        h['X-Robots-Tag'] = 'noindex'
    js = '{broken' if broken else '{"@context":"https://schema.org","@type":"Article","dateModified":"' + modified + '"}'
    html = f'<link rel="canonical" href="{canonical}"><h1>Test</h1><script type="application/ld+json">{js}</script>'
    if visible:
        html += f'<time itemprop="dateModified" datetime="{visible}">Updated</time>'
    if meta:
        html += f'<meta property="article:modified_time" content="{meta}">'
    return status, final, h, html


class LiveTests(unittest.TestCase):
    def run_check(self, lastmod=D, **kwargs):
        with patch.object(module, 'get', return_value=response(**kwargs)):
            return module.check((URL, lastmod))

    def test_passing(self):
        self.assertEqual(self.run_check()['errors'], [])

    def test_canonical(self):
        self.assertIn('canonical mismatch', self.run_check(canonical=module.BASE)['errors'])

    def test_indexing(self):
        self.assertIn('noindex', self.run_check(noindex=True)['errors'])

    def test_older_sitemap_date(self):
        self.assertIn('sitemap lastmod older than article schema date',
                      self.run_check(lastmod='2026-12-28')['errors'])

    def test_later_sitemap_date_is_warning(self):
        result = self.run_check(modified='2026-12-28')
        self.assertFalse(result['errors'])
        self.assertTrue(result['warnings'])

    def test_visible_date(self):
        self.assertIn('visible dateModified differs from JSON-LD',
                      self.run_check(visible='2026-12-27')['errors'])

    def test_og_date(self):
        self.assertIn('article:modified_time differs from JSON-LD',
                      self.run_check(meta='2026-12-27')['errors'])

    def test_json(self):
        self.assertIn('invalid JSON-LD', self.run_check(broken=True)['errors'])

    def test_redirect(self):
        self.assertTrue(any(x.startswith('HTTP') for x in self.run_check(final=module.BASE)['errors']))

    def test_foreign_origin_never_fetched(self):
        with patch.object(module, 'get') as mock:
            self.assertTrue(module.check(('https://example.com/', D))['errors'])
            mock.assert_not_called()


if __name__ == '__main__':
    unittest.main()
