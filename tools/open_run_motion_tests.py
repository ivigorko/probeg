"""Check rendered mobile scenes in the open-run landing."""
from io import BytesIO
import unittest

from PIL import Image
from playwright.sync_api import sync_playwright

from tools.visual_check import ORIGIN, ROOT, resources


class OpenRunMotionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        playwright = sync_playwright().start()
        cls.addClassCleanup(playwright.stop)
        cls.browser = playwright.chromium.launch()
        cls.addClassCleanup(cls.browser.close)

    def visit(self, width, height):
        page = self.browser.new_page(viewport={"width": width, "height": height})
        self.addCleanup(page.close)
        missing = set()
        page.route("**/*", lambda route: resources(route, ROOT, {}, missing))
        page.add_init_script("localStorage.setItem('probeg-consent', 'reject')")
        page.goto(ORIGIN + "/subbotnyaya-probezhka/")
        page.evaluate("document.fonts.ready")
        self.addCleanup(self.assertFalse, missing)
        return page

    def scroll(self, page, y):
        page.evaluate("""async y => {
            scrollTo({top: y, behavior: 'instant'});
            await new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done)));
        }""", y)

    def assert_art_in_screenshot(self, page, stage):
        bounds = stage.bounding_box()
        header = page.locator(".nav").bounding_box()["height"]
        top = max(int(header + 1), int(bounds["y"] + 1))
        bottom = min(page.viewport_size["height"], int(bounds["y"] + bounds["height"]))
        self.assertGreater(bottom - top, 90)
        screenshot = Image.open(BytesIO(page.screenshot())).convert("RGB")
        art = screenshot.crop((int(bounds["x"]), top, int(bounds["x"] + bounds["width"]), bottom))
        colors = art.getcolors(maxcolors=art.width * art.height)
        pink = sum(count for count, (r, g, b) in colors if r > 175 and g < 95 and 75 < b < 160)
        self.assertGreater(pink, 400, "The illustration is absent from the visible stage")

    def test_mobile_transitions_are_visible_reversible_and_keep_actions_reachable(self):
        for width, height in ((375, 844), (390, 844), (390, 535)):
            with self.subTest(width=width, height=height):
                page = self.visit(width, height)
                for scene, chapter in enumerate(("#run", "#park")):
                    stage = page.locator(chapter + " .stage")
                    bounds = stage.bounding_box()
                    header = page.locator(".nav").bounding_box()["height"]
                    top = bounds["y"] + page.evaluate("scrollY")
                    middle = round(top - header - bounds["height"] / 2)
                    delta = round(bounds["height"] / 8)
                    strokes = stage.locator("[data-layer=strokes]")
                    positions = []
                    for offset in (-delta, 0, delta, 0, -delta):
                        self.scroll(page, middle + offset)
                        positions.append(-float(strokes.get_attribute("stroke-dashoffset")) / 575)
                        if offset == 0:
                            self.assert_art_in_screenshot(page, stage)
                    self.assertLess(positions[0], positions[1])
                    self.assertLess(positions[1], positions[2])
                    self.assertAlmostEqual(positions[1], scene + 0.5, delta=0.03)
                    self.assertEqual(positions[:2], positions[:2:-1])
                if height == 844:
                    for y, chapter in ((440, "#run"), (1260, "#park")):
                        self.scroll(page, y)
                        self.assert_art_in_screenshot(page, page.locator(chapter + " .stage"))

                page.locator("#run .cta").focus()
                page.keyboard.press("Enter")
                self.assertEqual(page.evaluate("document.activeElement.id"), "park")
                page.keyboard.press("Tab")
                self.assertEqual(page.evaluate("document.activeElement.className"), "maplink")
                self.assertTrue(page.locator(".maplink").evaluate("a => a.matches(':focus-visible')"))
                page.keyboard.press("Shift+Tab")
                self.assertTrue(page.locator("#run .cta").evaluate("a => a === document.activeElement"))

                page.emulate_media(reduced_motion="reduce")
                page.wait_for_function("document.documentElement.classList.contains('quiet')")
                self.scroll(page, 440)
                self.assertEqual(page.locator("#run [data-layer=strokes]").get_attribute("stroke-dashoffset"), "0")
                self.assertTrue(page.locator(".maplink").is_visible())
                self.assertTrue(page.locator("#together .cta").is_visible())

    def test_mobile_final_scene_is_not_duplicated(self):
        page = self.visit(375, 844)
        self.scroll(page, 1455)
        park = page.locator("#park .stage")
        final = page.locator("#together .stage")
        self.assert_art_in_screenshot(page, park)
        self.assertEqual(park.locator("[data-layer=faces]").get_attribute("opacity"), "1")
        self.assertTrue(final.is_hidden())
        gap = page.evaluate('''() => document.querySelector("footer").getBoundingClientRect().top
            - document.querySelector("#together .copy").getBoundingClientRect().bottom''')
        self.assertAlmostEqual(gap, 0, delta=1)

        page.emulate_media(reduced_motion="reduce")
        page.wait_for_function("document.documentElement.classList.contains('quiet')")
        self.assertEqual(page.locator(".chapter .stage:visible").count(), 3)
        self.assertEqual(park.locator("[data-layer=faces]").get_attribute("opacity"), "0")
        self.assertEqual(final.locator("[data-layer=faces]").get_attribute("opacity"), "1")
        page.emulate_media(reduced_motion="no-preference")
        page.wait_for_function("document.documentElement.classList.contains('mobile-story')")
        self.assertTrue(final.is_hidden())

        page.emulate_media(media="print")
        self.assertEqual(page.locator(".chapter .stage:visible").count(), 3)
        page.emulate_media(media="screen")
        page.set_viewport_size({"width": 1280, "height": 844})
        page.wait_for_function("!document.documentElement.classList.contains('mobile-story')")
        self.assertNotEqual(final.evaluate("el => getComputedStyle(el).display"), "none")

        static_page = self.browser.new_page(
            viewport={"width": 375, "height": 844}, java_script_enabled=False)
        self.addCleanup(static_page.close)
        static_page.route("**/*", lambda route: resources(route, ROOT, {}, set()))
        static_page.goto(ORIGIN + "/subbotnyaya-probezhka/")
        self.assertEqual(static_page.locator(".chapter .stage:visible").count(), 3)
        self.assertEqual(static_page.locator("#park [data-layer=faces]").get_attribute("opacity"), "0")
        self.assertEqual(static_page.locator("#together [data-layer=faces]").get_attribute("opacity"), "1")
