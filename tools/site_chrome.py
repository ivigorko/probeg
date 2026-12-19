"""Render the club's navigation and footer into the published static HTML."""
import re
from html import escape
from pathlib import Path
from string import Template

if __package__:
    from .schedule_common import load_config, schedule_values
else:
    from schedule_common import load_config, schedule_values

ROOT = Path(__file__).resolve().parents[1]
MARK = re.compile(r'<!-- site-chrome:(nav|mobile(?:-arrow|-compact)?|footer(?:-article)?) -->')
LINK = re.compile(r'<a href="(/[^"]*)"( data-nav-only)?>([^<]+)</a>')


def render_file(path, root=ROOT):
    source = path.read_bytes().decode('utf-8')
    if not MARK.search(source):
        return source

    parts = re.split(r'^<!-- part:([a-z-]+) -->\n',
                     (root / 'data/site-chrome.tmpl').read_text(encoding='utf-8'), flags=re.M)[1:]
    fragments = dict(zip(parts[::2], parts[1::2], strict=True))
    items = [LINK.fullmatch(line) for line in fragments['links'].strip().splitlines()]
    if not items or not all(items):
        raise ValueError('Некорректные ссылки общего меню в data/site-chrome.tmpl')
    vk, phone, phone_label = fragments['contacts'].strip().splitlines()
    run = schedule_values(load_config(root / 'data/schedule.json')['free_run'])
    page = path.relative_to(root).as_posix()
    home, coach = page == 'index.html', page == 'trener-po-begu/index.html'

    def href(url):
        if home and url.startswith('/#'):
            return url[1:]
        if coach:
            return {'/#pricing': '#pricing', '/#faq': '#faq', '/#join': '#join',
                    '/trener-po-begu/': '#yana'}.get(url, url)
        return url

    def links(kind, indent):
        tags = []
        for url, nav_only, label in (item.groups() for item in items):
            if kind == 'footer' and nav_only:
                continue
            attrs = ' data-close' if kind == 'mobile' else ''
            if kind == 'desktop' and url == '/blog/' and page.startswith('blog/'):
                attrs = ' class="active"' + (' aria-current="page"' if page == 'blog/index.html' else '')
            tags.append(f'{indent}<a href="{href(url)}"{attrs}>{label}</a>')
        return '\n'.join(tags)

    slots = {
        'home_href': '#top' if home else '/',
        'logo_src': '/assets/trener/logo.webp' if coach else '/assets/logo.png',
        'logo_attrs': ' decoding="async"' if coach else '',
        'burger_attrs': ' aria-controls="mobileMenu"' if coach else '',
        'join_href': href('/#join'), 'run_day': run['short_day'],
        'run_time': run['time'], 'run_place': escape(run['place']),
        'vk_url': escape(vk, quote=True), 'vk_caption': escape(vk.removeprefix('https://')),
        'phone_url': escape('tel:' + phone, quote=True), 'phone_label': escape(phone_label),
        'desktop_links': links('desktop', '      '),
        'mobile_links': links('mobile', '  '), 'footer_links': links('footer', '        '),
    }

    def replace(match):
        kind = match[1]
        if kind.startswith('mobile'):
            extra = '' if kind == 'mobile-compact' else Template(fragments['mobile-extra']).substitute(
                slots, vk_suffix=' →' if kind == 'mobile-arrow' else '')
            return Template(fragments['mobile'].rstrip()).substitute(slots, mobile_extra=extra)
        return Template(fragments[kind].rstrip()).substitute(slots)

    return MARK.sub(replace, source)
