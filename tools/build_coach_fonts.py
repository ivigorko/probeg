"""Вырезать основные диапазоны символов для страницы тренера без изменения контуров."""
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parents[1]
FONT_DIR = ROOT / 'assets' / 'trener' / 'font'
# Остальные символы браузер берёт из исходного WOFF2 с тем же начертанием.
RANGES = (
    'U+0020-007E,U+00A0,U+00A9,U+00AB,U+00B0,U+00B7,U+00BB,U+0401,U+0410-044F,'
    'U+0451,U+2010-2015,U+2018-201F,U+2022,U+2026,U+202F,U+20BD,U+2116,U+2212'
)
WEIGHTS = {
    'jetbrainsmono': (400, 500, 700),
    'manrope': (400, 500, 600, 700, 800),
    'unbounded': (600, 800),
}


def build():
    codepoints = subset.parse_unicodes(RANGES)
    css = FONT_DIR.parent / 'coach.css'
    start = '/* Основные символы. Начало блока build_coach_fonts.py */'
    end = '/* Конец блока build_coach_fonts.py */'
    original = css.read_text(encoding='utf-8')
    before, generated = original.split(start)
    _, after = generated.split(end)
    rules = []
    for family, weights in WEIGHTS.items():
        for weight in weights:
            src = FONT_DIR / f'{family}-{weight}.woff2'
            dest = src.with_name(f'{src.stem}-core.woff2')
            options = subset.Options()
            options.name_IDs = ['*']
            options.layout_features = ['*']
            with TTFont(src, recalcTimestamp=False) as font:
                expected = set(font.getBestCmap()).intersection(codepoints)
                builder = subset.Subsetter(options=options)
                builder.populate(unicodes=codepoints)
                builder.subset(font)
                font.save(dest)
            with TTFont(dest) as result:
                if set(result.getBestCmap()) != expected:
                    raise ValueError(f'Потеряны символы в {dest.name}')
            print(dest.name, src.stat().st_size, dest.stat().st_size)
            rule, = (line for line in before.splitlines() if f'/{src.name})' in line)
            rules.append(rule.replace(src.name, dest.name).removesuffix('}') +
                         f';unicode-range:{RANGES}}}')

    updated = before + '\n'.join([start, *rules, end]) + after
    if updated != original:
        css.write_text(updated, encoding='utf-8', newline='\n')


if __name__ == '__main__':
    build()
