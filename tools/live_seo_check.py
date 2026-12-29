"""Read-only post-deployment checks for yanaprobeg.ru; no third-party API."""
import concurrent.futures
import json
import urllib.request
from datetime import date
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit
from xml.etree import ElementTree as ET

BASE = 'https://yanaprobeg.ru/'
ARTICLE_TYPES = {'BlogPosting', 'Article', 'NewsArticle'}


class Page(HTMLParser):
    def __init__(self, source):
        super().__init__()
        self.canonical = []
        self.robots = []
        self.h1 = 0
        self.scripts = []
        self.ld = None
        self.visible = {}
        self.modified_meta = []
        self.feed(source)

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == 'link' and 'canonical' in a.get('rel', '').lower().split():
            self.canonical.append(a.get('href', ''))
        if tag == 'meta' and a.get('name', '').lower() in ('robots', 'googlebot', 'yandex'):
            self.robots.append(a.get('content', ''))
        if tag == 'meta' and a.get('property') == 'article:modified_time':
            self.modified_meta.append(a.get('content', ''))
        if tag == 'time' and a.get('itemprop') in ('datePublished', 'dateModified'):
            self.visible.setdefault(a['itemprop'], []).append(a.get('datetime', ''))
        if tag == 'h1':
            self.h1 += 1
        if tag == 'script' and a.get('type') == 'application/ld+json':
            self.ld = ''

    def handle_data(self, data):
        if self.ld is not None:
            self.ld += data

    def handle_endtag(self, tag):
        if tag == 'script' and self.ld is not None:
            self.scripts.append(self.ld)
            self.ld = None


def get(url):
    request = urllib.request.Request(url, headers={'User-Agent': 'PROBeg SEO read-only check'})
    with urllib.request.urlopen(request, timeout=20) as response:
        return response.status, response.geturl(), response.headers, response.read().decode('utf-8', 'replace')


def day(value):
    return date.fromisoformat(value[:10])


def entries(value):
    if isinstance(value, list):
        for item in value:
            yield from entries(item)
    elif isinstance(value, dict):
        yield value
        yield from entries(value.get('@graph', []))


def check(row):
    url, lastmod = row
    errors, warnings = [], []
    record = {'url': url, 'lastmod': lastmod, 'errors': errors, 'warnings': warnings}
    try:
        if urlsplit(url).netloc != urlsplit(BASE).netloc or not url.startswith(BASE):
            errors.append('URL outside canonical origin')
            return record
        status, final, headers, html = get(url)
        page = Page(html)
        record.update(status=status, final=final, canonical=page.canonical, h1=page.h1)
        if status != 200 or final != url:
            errors.append(f'HTTP {status}, final {final}')
        if page.canonical != [url]:
            errors.append('canonical mismatch')
        if any('noindex' in x.lower() for x in page.robots + headers.get_all('X-Robots-Tag', [])):
            errors.append('noindex')
        if page.h1 != 1:
            errors.append(f'H1 count {page.h1}')
        if lastmod:
            day(lastmod)
        articles = []
        for script in page.scripts:
            try:
                for node in entries(json.loads(script)):
                    types = node.get('@type', [])
                    if isinstance(types, str):
                        types = [types]
                    if set(types) & ARTICLE_TYPES:
                        articles.append(node)
            except json.JSONDecodeError:
                errors.append('invalid JSON-LD')
        for article in articles:
            modified = article.get('dateModified') or article.get('datePublished')
            if not isinstance(modified, str):
                warnings.append('article date missing')
                continue
            record['schema_date'] = modified
            modified_day = day(modified)
            if lastmod and day(lastmod) < modified_day:
                errors.append('sitemap lastmod older than article schema date')
            elif lastmod and day(lastmod) > modified_day:
                # Meaningful changes outside the article body can be tracked
                # with lastmod without a new reader-facing byline date.
                warnings.append('sitemap lastmod newer than article schema date; review history')
            for field in ('datePublished', 'dateModified'):
                if article.get(field):
                    for shown in page.visible.get(field, []):
                        if day(shown) != day(article[field]):
                            errors.append(f'visible {field} differs from JSON-LD')
            for meta in page.modified_meta:
                if day(meta) != modified_day:
                    errors.append('article:modified_time differs from JSON-LD')
    except (OSError, ValueError, TypeError) as error:
        errors.append(str(error))
    return record


def main():
    status, final, _, raw = get(urljoin(BASE, 'sitemap.xml'))
    if status != 200 or final != urljoin(BASE, 'sitemap.xml'):
        raise SystemExit('sitemap not returned directly with HTTP 200')
    tree = ET.fromstring(raw)
    rows = [(n.findtext('{*}loc'), n.findtext('{*}lastmod')) for n in tree.findall('{*}url')]
    if not rows or any(not u for u, _ in rows) or len({u for u, _ in rows}) != len(rows):
        raise SystemExit('empty, missing or duplicate sitemap URL')
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        out = list(pool.map(check, rows))
    print(json.dumps(out, ensure_ascii=False, indent=2))
    failures = sum(bool(r['errors']) for r in out)
    warnings = sum(bool(r['warnings']) for r in out)
    print(f'{len(out)} URLs; {failures} errors, {warnings} date/review warnings')
    return 1 if failures else 0


if __name__ == '__main__':
    raise SystemExit(main())
