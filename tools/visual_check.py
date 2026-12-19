"""Сравнение последнего выпуска с подготовленной сборкой в одном Chromium."""

import argparse
import hashlib
import io
import json
import subprocess
import tarfile
from html import escape
from pathlib import Path

if __package__:
    from .site_chrome import render_file
else:
    from site_chrome import render_file
from tempfile import TemporaryDirectory
from urllib.parse import unquote, urlsplit

from PIL import Image, ImageChops
from playwright.sync_api import Error as BrowserError
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
SIZES = [(390, 844), (820, 1040), (1440, 930)]
ORIGIN = "https://preview.invalid"
# Не учитываем слабые отличия сглаживания. Изменение размера фиксируется всегда.
CHANNEL_DELTA = 16
MIN_PIXELS = 24


def snapshot(ref, dest):
    """Read published content from Git without running scripts from the old checkout."""
    digest = subprocess.check_output(
        ["git", "rev-parse", "--verify", "--end-of-options", ref + "^{commit}"], cwd=ROOT, text=True
    ).strip()
    archive = subprocess.check_output(["git", "archive", digest], cwd=ROOT)
    with tarfile.open(fileobj=io.BytesIO(archive)) as files:
        for member in files:
            path = Path(member.name)
            if (
                member.isfile()
                and path.name != "template.html"
                and (path.suffix == ".html" or path.parts[0] in ("assets", "data"))
            ):
                files.extract(member, dest, filter="data")
    return digest


def compare(before, after, dest):
    if before == after:
        return 0
    with Image.open(io.BytesIO(before)) as a, Image.open(io.BytesIO(after)) as b:
        width, height = max(a.width, b.width), max(a.height, b.height)

        def canvas(pic):
            layer = Image.new("RGB", (width, height), "white")
            layer.paste(pic)
            return layer

        delta = ImageChops.difference(canvas(a), canvas(b))
        r, g, blue = delta.split()
        largest = ImageChops.lighter(ImageChops.lighter(r, g), blue)
        mask = largest.point(lambda value: 255 if value > CHANNEL_DELTA else 0)
        changed = mask.histogram()[255]
        if a.size == b.size and changed < MIN_PIXELS:
            return 0
        # Различия высоты или ширины важны даже на сплошном белом фоне.
        if a.size != b.size:
            mask.paste(255, (min(a.width, b.width), 0, width, height))
            mask.paste(255, (0, min(a.height, b.height), width, height))
            changed = mask.histogram()[255]
        mask.convert("1").save(dest)
        return changed


def resources(route, root, fonts, missing):
    url = urlsplit(route.request.url)
    if url.scheme == "https" and url.netloc == "preview.invalid":
        target = (root / unquote(url.path).lstrip("/")).resolve()
        if target.is_dir():
            target /= "index.html"
        if target.is_relative_to(root) and target.is_file():
            if target.suffix == ".html":
                route.fulfill(body=render_file(target, root), content_type="text/html; charset=utf-8")
            else:
                route.fulfill(path=target)
        else:
            missing.add(url.path)
            route.fulfill(status=404, body="")
    elif url.scheme == "https" and url.netloc in ("fonts.googleapis.com", "fonts.gstatic.com"):
        key = route.request.url
        if key not in fonts:
            res = route.fetch(max_redirects=0, timeout=20000, max_retries=2)
            if not res.ok:
                raise RuntimeError(f"Ошибка загрузки шрифта {res.status}")
            fonts[key] = (res.body(), res.headers["content-type"])
        body, mime = fonts[key]
        route.fulfill(body=body, content_type=mime, headers={"access-control-allow-origin": "*"})
    else:
        # Не отправляем события, не обращаемся к платёжным сервисам.
        # Для 404 проверяем статическую версию без анимированной сцены.
        route.abort()


def capture(browser, root, path, size, fonts):
    width, height = size
    page = browser.new_page(
        viewport={"width": width, "height": height},
        locale="ru-RU",
        timezone_id="Europe/Moscow",
        reduced_motion="reduce",
        service_workers="block",
    )
    page.set_default_timeout(30000)
    missing = set()
    page.route("**/*", lambda route: resources(route, root, fonts, missing))
    page.add_init_script("localStorage.setItem('probeg-consent', 'reject')")
    try:
        page.goto(ORIGIN + "/" + capture_path(root, path), wait_until="load")
        page.add_style_tag(content="html {scroll-behavior:auto!important} * {transition:none!important}")
        page.evaluate("""async () => {
          document.querySelectorAll('svg').forEach(svg => {
            svg.pauseAnimations(); svg.setCurrentTime(0);
          });
          await Promise.all([...document.images].map(img => {
            img.loading = 'eager'; return img.decode();
          }));
          for (const effect of document.getAnimations()) {
            if (effect.effect.getComputedTiming().endTime === Infinity) {
              effect.pause();
              effect.currentTime = 0;
            } else {
              effect.finish();
            }
          }
          await document.fonts.ready;
          if ([...document.fonts].some(font => font.status === 'error'))
            throw Error('Ошибка загрузки шрифта');
          await new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done)));
        }""")
        if missing:
            raise RuntimeError(f"Не загружены файлы {sorted(missing)}")
        if page.evaluate("document.documentElement.scrollWidth > innerWidth + 1"):
            raise RuntimeError("Обнаружена горизонтальная прокрутка")

        def shot(full=False):
            return page.screenshot(full_page=full, animations="disabled", caret="hide")

        yield "страница", shot(True)
        if path == "index.html":
            for section in ("schedule", "pricing"):
                page.locator("#" + section).evaluate("e => e.scrollIntoView({behavior:'instant'})")
                page.wait_for_function("() => document.readyState === 'complete'")
                page.evaluate(
                    "() => new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done)))"
                )
                yield section, shot()
            page.evaluate("scrollTo(0,0)")
            if width <= 820:
                page.locator("#burger").click()
                yield "меню", shot()
                page.locator("#burger").click()
            page.locator("#openCookiePrefs").evaluate("el => el.click()")
            page.wait_for_selector("#cookieBanner.show")
            yield "cookies", shot()
        elif path == "blog/":
            page.locator("#blog-more button").click()
            page.evaluate("scrollTo(0,0)")
            yield "все-статьи", shot(True)
    finally:
        page.close()


def capture_path(directory, path):
    # Compare the same feed before and after the URL move, using each version's base URL.
    if path == "blog/" and not (directory / "blog/index.html").is_file():
        return "blog.html"
    return path


def routes(directory):
    paths = {p.relative_to(directory).as_posix() for p in directory.rglob("*.html")}
    if {"blog.html", "blog/index.html"} & paths:
        paths.difference_update({"blog.html", "blog/index.html"})
        paths.add("blog/")
    return paths


def fingerprint(directory):
    """Привязка подтверждения к сборке. Сглаживание текста может отличаться между запусками."""
    digest = hashlib.sha256()
    for path in sorted(p for p in directory.rglob("*") if p.is_file()):
        digest.update(path.relative_to(directory).as_posix().encode() + b"\0")
        digest.update(hashlib.sha256(path.read_bytes()).digest())
    return digest.hexdigest()


def report(out, rows, base, head, approval):
    problems = [r for r in rows if r["status"] != "Совпадает"]
    failed = any(r["status"] == "Ошибка" for r in rows)
    token = ""
    if problems and not failed:
        payload = [base, head, [(r["label"], r["status"], r["hash"]) for r in problems]]
        token = hashlib.sha256(json.dumps(payload).encode()).hexdigest()[:20]
    accepted = bool(token and approval == token)
    result = (
        "Ошибка проверки"
        if failed
        else ("Различия подтверждены" if accepted else "Нужен просмотр" if problems else "Без отличий")
    )
    summary = f"{result}. Проверок: {len(rows)}. Отличий и ошибок: {len(problems)}."
    (out / "result.json").write_text(
        json.dumps(
            {
                "base": base,
                "head": head,
                "summary": summary,
                "approval": token,
                "rows": rows,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    info = f"Код подтверждения для этой версии: {token}" if token else ""
    parts = [
        """<!doctype html><html lang="ru"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>ПРОБег. Проверка страниц</title>
<style>
*{box-sizing:border-box}body{max-width:1450px;margin:auto;padding:28px 4%;font:16px/1.5 system-ui;color:#251525;background:#fff9f5}
h1{font-size:clamp(24px,4vw,48px);line-height:1.12}header{border-top:5px solid #ec1e76}
summary{padding:14px 0;cursor:pointer;font-weight:650}details{border-bottom:1px solid #d5c7ce}
div{display:flex;gap:14px;max-height:76vh;overflow:auto;background:#ede7e5}a{flex:1;min-width:200px;color:#351529}
img{display:block;width:100%;height:auto}strong{display:block;color:#a61054}small{font-size:14px}
</style><header><h1>ПРОБег. Проверка страниц</h1>""",
        f"<p>{summary}</p><small>Опубликовано {base[:8]} · На проверке {head[:8]}</small>",
        f"<strong>{info}</strong><p>Белым на чёрном отмечены отличия. Откройте снимок для просмотра в полном размере.</p></header>",
    ]
    for row in sorted(rows, key=lambda x: x["status"] == "Совпадает"):
        title = escape(row["label"] + " · " + row["status"])
        parts.append(f"<details><summary>{title}</summary>")
        if row.get("error"):
            parts.append(f"<p>{escape(row['error'])}</p>")
        if row.get("pixels"):
            parts.append(f"<p>Изменённых пикселей: {row['pixels']}</p>")
        parts.append("<div>")
        for name, file in row["files"].items():
            parts.append(f'<a href="{file}">{name}<img loading="lazy" src="{file}" alt="{name}"></a>')
        parts.append("</div></details>")
    (out / "index.html").write_text("".join(parts) + "</html>", encoding="utf-8")
    review = f"\n\n{info}" if info else ""
    status = (
        f"### Сравнение скриншотов\n\n{summary}\n\nЭталон `{base[:8]}` · Версия `{head[:8]}`{review}"
    )
    (out / "summary.md").write_text(status, encoding="utf-8")
    print(status, flush=True)
    return 2 if failed else int(bool(problems) and not accepted)


def run(args):
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    current = args.site.resolve(strict=True)
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    rows, fonts = [], {}
    with TemporaryDirectory() as temp, sync_playwright() as pw:
        previous = Path(temp).resolve()
        base = snapshot(args.base, previous)
        old, new = routes(previous), routes(current)
        if "index.html" not in old or "index.html" not in new:
            raise RuntimeError("Не найдена главная страница")
        paths = sorted(old | new)
        content_hash = fingerprint(current)
        if args.smoke:
            paths = ["index.html"]
        browser = pw.chromium.launch()
        for path in paths:
            print(path, flush=True)
            for size in SIZES:
                label = f"{path} · {size[0]} px"
                try:
                    left = dict(capture(browser, previous, path, size, fonts)) if path in old else {}
                    right = dict(capture(browser, current, path, size, fonts)) if path in new else {}
                    for state in dict.fromkeys([*left, *right]):
                        a, b = left.get(state), right.get(state)
                        prefix = f"{len(rows):03}-{size[0]}"
                        files = {}
                        pixels = 0
                        if a is not None and b is not None:
                            diff = prefix + "-diff.png"
                            pixels = compare(a, b, out / diff)
                            status = "Изменено" if pixels else "Совпадает"
                        else:
                            status = "Добавлено" if b else "Удалено"
                        for caption, data, suffix in [
                            ("Опубликовано", a, "before"),
                            ("Новая версия", b, "after"),
                        ]:
                            if data and (suffix == "after" or status != "Совпадает"):
                                files[caption] = f"{prefix}-{suffix}.png"
                                (out / files[caption]).write_bytes(data)
                        if pixels:
                            files["Отличия"] = diff
                        rows.append(
                            {
                                "label": f"{label} · {state}",
                                "status": status,
                                "files": files,
                                "pixels": pixels,
                                "hash": content_hash,
                            }
                        )
                except (RuntimeError, OSError, BrowserError, ValueError) as exc:
                    print("Ошибка проверки", label, str(exc)[:240], flush=True)
                    rows.append(
                        {"label": label, "status": "Ошибка", "files": {}, "error": str(exc)[:500]}
                    )
                    if len([r for r in rows if r["status"] == "Ошибка"]) >= 3:
                        browser.close()
                        return report(out, rows, base, head, "")
        browser.close()
    return report(out, rows, base, head, args.approval)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", required=True)
    parser.add_argument("--site", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--approval", default="")
    parser.add_argument("--smoke", action="store_true", help="Быстрая локальная проверка главной")
    raise SystemExit(run(parser.parse_args()))
