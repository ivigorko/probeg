"""Copy only public site files to a new directory outside the source tree."""
import argparse
import shutil
from pathlib import Path

if __package__:
    from .site_chrome import render_file
else:
    from site_chrome import render_file

ROOT = Path(__file__).resolve().parents[1]
PAGES = ('index.html', 'blog.html', 'privacy-policy.html', 'terms.html', '404.html',
         'trener-po-begu/index.html', 'subbotnyaya-probezhka/index.html')
STATIC = ('CNAME', '.nojekyll', 'robots.txt', 'llms.txt', 'sitemap.xml',
          'apple-touch-icon.png', 'favicon.ico')
ASSET_TYPES = {'.png', '.jpg', '.jpeg', '.webp', '.avif', '.css', '.js', '.woff2', '.ico'}


def public_files(root=ROOT):
    files = [root / name for name in PAGES + STATIC]
    files.append(root / 'data/schedule.json')
    for folder in ('blog', '4-lapy'):
        files.extend(p for p in (root / folder).glob('*.html') if p.name != 'template.html')
    files.extend(p for p in (root / 'assets').rglob('*')
                 if p.suffix.lower() in ASSET_TYPES
                 and not any(part.startswith('.') for part in p.relative_to(root).parts))
    for path in sorted(files):
        if not path.is_file() or path.resolve() != path or path.name == 'template.html':
            raise ValueError(f'Unexpected path: {path}')
        yield path.relative_to(root)


def build(destination, root=ROOT):
    destination = destination.resolve()
    if destination.is_relative_to(root):
        raise ValueError('Choose a new directory outside the repository')
    files = list(public_files(root))
    destination.mkdir(parents=True, exist_ok=False)
    for relative in files:
        output = destination / relative
        output.parent.mkdir(exist_ok=True, parents=True)
        if relative.suffix == '.html':
            output.write_bytes(render_file(root / relative, root).encode('utf-8'))
        else:
            shutil.copyfile(root / relative, output)
    return len(files)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination', type=Path)
    print(build(parser.parse_args().destination), 'files')
