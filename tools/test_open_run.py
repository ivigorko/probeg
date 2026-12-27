"""Keep the open run, its weekly schedule and inbound links consistent."""
import json
import re
import unittest
from pathlib import Path

from tools.site_chrome import render_file

ROOT = Path(__file__).resolve().parents[1]
PATH = '/subbotnyaya-probezhka/'


class OpenRunTests(unittest.TestCase):
    def test_schedule_and_map(self):
        page = render_file(ROOT / PATH.strip('/') / 'index.html')
        run = json.loads((ROOT / 'data/schedule.json').read_text('utf-8'))['free_run']
        graph = json.loads(re.search(
            r'<script type="application/ld\+json">(.*?)</script>', page, re.S
        ).group(1))['@graph']
        service = next(item for item in graph if item['@type'] == 'Service')
        hours = service['hoursAvailable']
        self.assertEqual(hours['dayOfWeek'], 'https://schema.org/' + run['dayOfWeek'])
        self.assertEqual(hours['opens'], run['time'] + ':00')
        self.assertIn(f'<time datetime="{run["time"]}">{run["time"]}</time>', page)
        park = service['availableChannel']['serviceLocation']
        self.assertEqual(park['name'].lower(), run['place'].lower())
        self.assertIn(park['hasMap'], page.split('</head>')[1])
        self.assertIn('https://yandex.ru/map-widget/', page)
        self.assertEqual(service['offers']['price'], '0')
        self.assertIn('href="/blog/gde-begat-v-simferopole.html#shevchenko"', page)
        self.assertIn('href="/trener-po-begu/#start"', page)
        self.assertIn('href="/#schedule"', page)

    def test_run_page_controls_and_link(self):
        page = render_file(ROOT / PATH.strip('/') / 'index.html')
        self.assertNotIn('id="still"', page)
        self.assertNotIn('Записываться заранее', page)
        self.assertIn('href="#park"', page)
        self.assertIn('id="park"', page)
        home = render_file(ROOT / 'index.html')
        self.assertIn(f'class="run-link" href="{PATH}"', home)

    def test_incoming_links(self):
        for name in ('index.html', 'blog/gde-begat-v-simferopole.html',
                     'trener-po-begu/index.html'):
            with self.subTest(page=name):
                self.assertIn(f'href="{PATH}"', render_file(ROOT / name))
