"""Проверки посадочной с анимацией. ВК, буфер обмена и счётчик заменены локально."""
import unittest

from playwright.sync_api import sync_playwright

from tools.visual_check import ORIGIN, ROOT, resources


class CoachTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pw = sync_playwright().start()
        cls.addClassCleanup(pw.stop)
        cls.browser = pw.chromium.launch()
        cls.addClassCleanup(cls.browser.close)

    def visit(self, width=390, height=844, fragment='', first_visit=False, mobile=False):
        page = self.browser.new_page(viewport={'width': width, 'height': height},
                                     is_mobile=mobile, has_touch=mobile)
        self.addCleanup(page.close)
        page.set_default_timeout(6000)
        missing = set()
        self.addCleanup(self.assertFalse, missing)
        page.route('**/*', lambda route: resources(route, ROOT, {}, missing))
        if not first_visit:
            page.add_init_script("localStorage.setItem('probeg-consent', 'reject')")
        page.goto(ORIGIN + '/trener-po-begu/' + fragment)
        page.evaluate('document.fonts.ready')
        page.add_style_tag(content='* {transition: none !important}')
        return page

    def test_same_menu_style_as_home(self):
        urls = ('/blog/', '/blog/beg-zimoy-v-simferopole.html',
                '/blog/oktyabr-2026.html', '/privacy-policy.html', '/terms.html')
        for width in (1440, 1406, 940, 390):
            page = self.visit(width)
            reference = None
            for path in ('/', *urls):
                with self.subTest(width=width, path=path):
                    page.goto(ORIGIN + path)
                    page.evaluate('document.fonts.ready')
                    mobile = width == 390
                    if mobile:
                        page.locator('#burger').click()
                        page.locator('#mobileMenu').wait_for()
                    actual = page.evaluate("""() => {
                        const mobile = innerWidth <= 860;
                        const menu = document.querySelector(mobile ? '#mobileMenu' : '.nav-links');
                        const style = element => {
                            const s = getComputedStyle(element);
                            return [s.fontFamily, s.fontSize, s.fontWeight,
                                s.letterSpacing, s.lineHeight, s.padding, s.gap];
                        };
                        const rect = element => {
                            const r = element.getBoundingClientRect();
                            return [r.x, r.width, r.height].map(v => Math.round(v * 10) / 10);
                        };
                        return [
                            style(menu), rect(menu), style(document.querySelector('footer')),
                            ...Array.from(menu.querySelectorAll('a'), a =>
                                [a.textContent.trim(), style(a), rect(a)]),
                            ...Array.from(document.querySelectorAll('.nav-phone, .nav-cta'), a =>
                                [style(a), rect(a)]),
                        ];
                    }""")
                    if reference is None:
                        reference = actual
                    else:
                        self.assertEqual(reference, actual)
                    if mobile:
                        page.locator('#burger').click()
                        page.locator('#mobileMenu').wait_for(state='hidden')

    def test_first_visit(self):
        for width, height in [(320, 568), (390, 844), (820, 1040), (1366, 768)]:
            with self.subTest(width=width):
                page = self.visit(width, height, first_visit=True)
                page.wait_for_selector('#cookieBanner.show')
                cta = page.locator('.opening [data-book]')
                rect = cta.bounding_box()
                banner = page.locator('#cookieBanner').bounding_box()
                self.assertTrue(rect['y'] + rect['height'] <= banner['y'] or
                                rect['x'] + rect['width'] <= banner['x'])
                cta.click()
                self.assertTrue(page.locator('#join-form').is_visible())
                page.keyboard.press('Escape')
                page.locator('#cookieReject').click()
                self.assertEqual(page.evaluate('typeof window.ym'), 'undefined')

    def test_scroll_menu_and_film(self):
        page = self.visit()
        nav = page.locator('nav.nav')
        stage = page.locator('#film-stage')
        height = stage.bounding_box()['height']

        def scroll(y):
            page.evaluate("y => window.scrollTo({top: y, behavior: 'instant'})", y)
            page.evaluate("() => new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done)))")

        scroll(240)
        self.assertLessEqual(nav.bounding_box()['y'] + nav.bounding_box()['height'], 0)
        self.assertTrue(page.evaluate("!!document.elementFromPoint(innerWidth / 2, 10).closest('.shot')"))
        self.assertEqual(stage.bounding_box()['height'], height)
        scroll(237)
        self.assertLess(nav.bounding_box()['y'], 0)
        scroll(225)
        self.assertEqual(nav.bounding_box()['y'], 0)
        page.locator('#burger').click()
        scroll(300)
        self.assertEqual(nav.bounding_box()['y'], 0)
        page.locator('#burger').click()
        scroll(400)
        self.assertLess(nav.bounding_box()['y'], 0)
        nav.locator('a').first.focus()
        self.assertEqual(nav.bounding_box()['y'], 0)

    def test_animation_starts_with_poster_and_four_frames(self):
        page = self.visit()
        page.wait_for_load_state('networkidle')
        timings = page.evaluate("""() => performance.getEntriesByType('resource')
            .filter(entry => entry.name.includes('/assets/trener/run/'))
            .map(entry => [entry.name.split('/').pop(), entry.startTime, entry.responseEnd])""")
        frames = {name: (start, end) for name, start, end in timings}
        self.assertEqual(set(frames), {f'{i:03}.webp' for i in range(5)})
        self.assertTrue(all(start >= frames['000.webp'][1]
                            for name, (start, _) in frames.items() if name != '000.webp'))
        self.assertEqual({p.name for p in (ROOT / 'assets/trener/run').glob('*.webp')},
                         {f'{i:03}.webp' for i in range(116)})

    def test_mobile_swipe_stops_on_exact_frame(self):
        page = self.visit(mobile=True)
        page.evaluate("""() => Object.defineProperty(navigator, 'connection', {
            configurable: true, value: {downlink: 1.6, rtt: 150, saveData: false}
        })""")
        for target in (68, 23, 115, 0):
            page.evaluate("""async target => {
                const stage = document.querySelector('#film-stage');
                const from = scrollY, to = stage.offsetHeight * 1.85 * target / 115;
                for (let i = 1; i <= 12; i++) {
                    await new Promise(requestAnimationFrame);
                    scrollTo({top: from + (to - from) * i / 12, behavior: 'instant'});
                }
            }""", target)
            page.wait_for_function("""target => {
                const film = document.querySelector('#film');
                return Number(film.dataset.frame) === target && film.complete &&
                    film.naturalWidth === 1792 && film.naturalHeight === 1008;
            }""", arg=target)
            self.assertTrue(page.locator('#film').get_attribute('src').endswith(f'/{target:03}.webp'))
        page.emulate_media(reduced_motion='reduce')
        page.wait_for_selector('#coach:not(.pinned)')
        self.assertEqual(page.locator('#film').get_attribute('data-frame'), '0')

    def test_landscape_menu(self):
        page = self.visit(844, 390)
        page.locator('#burger').click()
        for item in page.locator('#mobileMenu a').all():
            item.scroll_into_view_if_needed()
            self.assertTrue(item.evaluate("""a => {
                const r = a.getBoundingClientRect();
                return a.contains(document.elementFromPoint(r.x+r.width/2, r.y+r.height/2));
            }"""), item.inner_text())
        page.keyboard.press('Escape')
        self.assertFalse(page.locator('#mobileMenu').is_visible())

    def test_direct_link_and_animation(self):
        page = self.visit(fragment='#yana')
        page.wait_for_selector('#film-stage[data-scene="2"] #yana:not([inert])')
        page.locator('[data-choice="3"]').click()
        page.locator('.next-part').click()
        page.wait_for_selector('#film-stage[data-scene="3"] #stride:not([inert])')
        page.locator('#next-question').click()
        page.locator('#together [data-book]').click()
        self.assertIn('42,2', page.locator('#message').input_value())

    def test_vk_goals(self):
        page = self.visit(first_visit=True)
        page.wait_for_selector('#cookieBanner.show')
        page.locator('#cookieAccept').click()
        self.assertTrue(page.evaluate('window.probegAnalyticsAllowed()'))
        page.evaluate("""() => {
            window.goals = [];
            window.ym = (id, method, name) => window.goals.push(name);
            window.open = url => window.goals.push(url);
            Object.defineProperty(navigator, 'clipboard', {value: {
                writeText: async text => {
                    if (!window.canCopy) throw Error('denied');
                    window.copied = text;
                }
            }});
            document.execCommand = () => false;
        }""")
        page.locator('#join .go[data-book]').click()
        message = page.locator('#message')
        draft = message.input_value()
        self.assertIn(page.locator('#invitation + p strong').inner_text(), draft)
        link = page.locator('#open-vk')
        link.click()
        self.assertTrue(page.locator('#manual-vk').is_visible())
        message.fill('')
        link.click()
        self.assertEqual(page.evaluate('goals'), ['coach_form_open'])
        message.fill(draft)
        page.evaluate('window.canCopy = true')
        link.click()
        self.assertEqual(page.evaluate('copied'), draft)
        self.assertCountEqual(page.evaluate('goals'), [
            'coach_form_open', 'coach_draft_copied', 'coach_vk_click', 'contact_vk_click', link.get_attribute('href')
        ])
