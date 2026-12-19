from __future__ import annotations

import copy
import json
import sys
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))

import check_schedule
import schedule_common
from schedule_common import apply_schedule, load_config, read_html
from site_chrome import render_file


def footer(text):
    return '<span style="display:block;padding:4px 0;font-size:0.95rem;">' + text + '</span>'


class ScheduleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.config = load_config()
        cls.free_run = cls.config['free_run']

    def test_day_time_and_place_are_corrected_together(self):
        cases = (
            (footer('ВТ 19:15 · Гагаринский парк'), footer('СБ 10:00 · парк Шевченко')),
            ('Каждый вторник в 19:15 — открытая пробежка у Гагаринского парка.',
             'Каждую субботу в 10:00 — открытая пробежка в парке Шевченко.'),
            ('Бесплатная открытая пробежка (вторник, 19:15, Гагаринский парк)',
             'Бесплатная открытая пробежка (суббота, 10:00, парк Шевченко)'),
        )
        for source, expected in cases:
            with self.subTest(source=source):
                updated, references = apply_schedule(source, self.free_run)
                self.assertEqual(expected, updated)
                self.assertEqual(1, len(references))

    def test_individual_stale_fields_are_detected(self):
        expected = footer('СБ 10:00 · парк Шевченко')
        for source in ('ВТ 10:00 · парк Шевченко', 'СБ 19:15 · парк Шевченко',
                       'СБ 10:00 · Гагаринский парк'):
            with self.subTest(source=source):
                self.assertEqual(expected, apply_schedule(footer(source), self.free_run)[0])

    def test_unrelated_days_places_and_card_are_preserved(self):
        source = ('Среда 19:00, пятница 19:00, воскресенье 09:00. '
                  'Интенсивная работа (вторник). Гагаринский парк, Салгирка. '
                  'СР 19:00 · Гагаринский парк\r\n'
                  '<span class="day-name">Среда</span>\r\n'
                  '        <span class="day-time">19:00</span>\r\n'
                  '        <p class="day-what">Темповая / интервалы.</p>')
        self.assertEqual((source, []), apply_schedule(source, self.free_run))

    def test_schema_for_other_training_days_is_preserved(self):
        source = ('{ "@type": "OpeningHoursSpecification", "dayOfWeek": "Wednesday", '
                  '"opens": "19:00", "closes": "20:30" }')
        self.assertEqual((source, []), apply_schedule(source, self.free_run))

    def test_new_schema_has_no_invented_end_time(self):
        source = read_html(schedule_common.ROOT / 'index.html')
        import re
        data = json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', source, re.DOTALL)[1])
        hours = data['openingHoursSpecification']
        free = next(item for item in hours if item['dayOfWeek'] == 'Saturday')
        self.assertEqual('10:00', free['opens'])
        self.assertNotIn('closes', free)
        self.assertEqual(['Wednesday', 'Friday', 'Sunday'],
                         [item['dayOfWeek'] for item in hours if item is not free])

    def test_all_registered_contexts_are_idempotent(self):
        for name, count in self.config['expected_reference_counts'].items():
            with self.subTest(page=name):
                source = read_html(schedule_common.ROOT / name)
                updated, references = apply_schedule(source, self.free_run)
                self.assertEqual(source, updated)
                self.assertEqual(count, len(references))
                self.assertEqual(updated, apply_schedule(updated, self.free_run)[0])

    def test_shared_schedule_uses_live_config_without_page_registration(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'data').mkdir()
            (root / 'data/site-chrome.tmpl').write_bytes(
                (schedule_common.ROOT / 'data/site-chrome.tmpl').read_bytes())
            config = dict(self.config, free_run=dict(
                self.free_run, dayOfWeek='Tuesday', effective_from='2026-10-13',
                time='11:15', place='парк Победы', meeting_point='в парке Победы'))
            (root / 'data/schedule.json').write_text(json.dumps(config), encoding='utf-8')
            page = root / 'article.html'
            page.write_text('<!-- site-chrome:mobile --><!-- site-chrome:footer -->', encoding='utf-8')
            rendered = render_file(page, root)
            updated, refs = apply_schedule(rendered, config['free_run'])
            self.assertEqual(rendered, updated)
            self.assertEqual(2, len(refs))
            self.assertIn('ВТ 11:15 — бесплатно', rendered)
            self.assertIn('ВТ 11:15 · парк Победы', rendered)
            self.assertNotIn('10:00', rendered)

    def test_running_coach_article_keeps_free_run_in_sync(self):
        article = render_file(schedule_common.ROOT / 'blog/trener-po-begu-simferopol.html')
        changed = dict(self.free_run, dayOfWeek='Tuesday', time='11:15',
                       place='парк Победы', meeting_point='в парке Победы')
        updated, references = apply_schedule(article, changed)
        self.assertEqual(len(references), 3)
        self.assertIn('открытая пробежка по вторникам. Она бесплатная каждую неделю. '
                      'Встречаемся в 11:15 в парке Победы.', updated)
        self.assertEqual(article, apply_schedule(updated, self.free_run)[0])

    def test_coach_free_run_including_booking(self):
        source = render_file(schedule_common.ROOT / 'trener-po-begu/index.html')
        changed = dict(self.free_run, dayOfWeek='Tuesday', time='11:15',
                       place='парк Победы', meeting_point='в парке Победы')
        updated, _ = apply_schedule(source, changed)
        for expected in (
            'в парке Победы каждый вторник в 11:15', 'Симферополь · Парк Победы',
            'Бежим<br>во вторник?', 'Встречаемся в <strong>11:15</strong>',
            'Записаться на вторник', 'Вт, 11:15</strong>Парк Победы',
            'Приду во вторник в 11:15. Где встречаемся в парке Победы?',
            'Ср, 19:00', 'Пт, 19:00', 'Вс, 09:00',
        ):
            with self.subTest(expected=expected):
                self.assertIn(expected, updated)
        self.assertEqual(updated, apply_schedule(updated, changed)[0])
        self.assertEqual(source, apply_schedule(updated, self.free_run)[0])

    def test_line_endings_are_preserved(self):
        source = footer('ВТ 19:15 · Гагаринский парк') + '\r\nСреда 19:00\r\n'
        self.assertEqual(footer('СБ 10:00 · парк Шевченко') + '\r\nСреда 19:00\r\n',
                         apply_schedule(source, self.free_run)[0])

    def test_future_change_updates_day_time_and_place(self):
        free_run = dict(self.free_run, dayOfWeek='Thursday', time='18:30',
                        place='парк Победы', meeting_point='в парке Победы')
        source = 'Каждую субботу в 10:00 — открытая пробежка в парке Шевченко.'
        expected = 'Каждый четверг в 18:30 — открытая пробежка в парке Победы.'
        self.assertEqual(expected, apply_schedule(source, free_run)[0])
        self.assertEqual(expected, apply_schedule(expected, free_run)[0])

    def test_invalid_configuration_is_rejected(self):
        for fields in ({'time': '25:00'}, {'dayOfWeek': 'Unknown'}, {'place': ''},
                       {'meeting_point': '<script>'}, {'effective_from': '2026-10-11'}):
            with self.subTest(fields=fields), TemporaryDirectory() as folder:
                config = copy.deepcopy(self.config)
                config['free_run'].update(fields)
                path = Path(folder) / 'schedule.json'
                path.write_text(json.dumps(config), encoding='utf-8')
                with patch.object(schedule_common, 'CONFIG_PATH', path), self.assertRaises(ValueError):
                    load_config()

    def test_missing_unregistered_and_stale_references_fail_check(self):
        for text, count in (('нет расписания', 1), (footer('ВТ 19:15 · Гагаринский парк'), 1),
                            (footer('СБ 10:00 · парк Шевченко'), 0)):
            with self.subTest(text=text, count=count), TemporaryDirectory() as folder:
                path = Path(folder) / 'index.html'
                path.write_text(text, encoding='utf-8')
                counts = {'index.html': count} if count else {}
                config = dict(self.config, expected_reference_counts=counts)
                with patch.object(check_schedule, 'load_config', return_value=config), \
                     patch.object(check_schedule, 'public_html_files', return_value=[path]), \
                     patch.object(check_schedule, 'relative_path', return_value='index.html'), \
                     redirect_stdout(StringIO()):
                    self.assertEqual(1, check_schedule.main())


if __name__ == '__main__':
    unittest.main()
