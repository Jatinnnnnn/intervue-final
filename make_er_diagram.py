"""Regenerate docs/ER-DIAGRAM.svg from app/models.py.

Run after changing the models:  python make_er_diagram.py
Positions are fixed below; the columns, keys and relations are read from the ORM,
so the picture can never drift away from the real schema.
"""
from pathlib import Path

from app.config import ROOT
from app.models import Base

WIDTH, ROW, HEADER = 300, 19, 30
LAYOUT = {           # table -> (x, y)
    'users': (70, 40),
    'auth_sessions': (70, 300),
    'resumes': (70, 520),
    'interviews': (430, 40),
    'interview_reports': (430, 470),
    'questions': (800, 40),
    'answers': (800, 250),
    'evaluations': (1140, 40),
    'evaluation_criteria': (1140, 290),
}
# Explicit orthogonal routes: (path, label position, label text)
EDGES = [
    ('M370,112 H400 V169 H430', (385, 108), '1 : N'),
    ('M240,184 V300', (240, 246), '1 : N'),
    ('M70,150 H40 V600 H70', (55, 592), '1 : N'),
    ('M370,600 H400 V210 H430', (400, 400), '1 : N'),
    ('M730,102 H800', (765, 94), '1 : N'),
    ('M950,165 V250', (950, 212), '1 : 1'),
    ('M1100,312 H1120 V131 H1140', (1120, 220), '1 : 1'),
    ('M1290,222 V290', (1290, 260), '1 : N'),
    ('M580,298 V470', (580, 388), '1 : 1'),
]
INK, FOREST, IVORY, COPPER = '#122a23', '#1d4636', '#faf8f3', '#b96b43'


def geometry(table):
    x, y = LAYOUT[table]
    height = HEADER + ROW * len(Base.metadata.tables[table].columns)
    return x, y, x + WIDTH, y + height


def main():
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="1470" height="800" viewBox="0 0 1470 800" '
             f'font-family="Segoe UI, Helvetica, Arial, sans-serif">',
             f'<rect width="1470" height="800" fill="{IVORY}"/>',
             f'<text x="40" y="26" font-size="15" font-weight="700" fill="{INK}">'
             f'Intervue — database schema (9 tables, SQLite file intervue.sqlite3)</text>']
    # relations first, so the boxes cover the line ends
    for path, (lx, ly), label in EDGES:
        parts.append(f'<path d="{path}" fill="none" stroke="{COPPER}" stroke-width="1.4" opacity="0.75"/>')
        parts.append(f'<text x="{lx}" y="{ly}" font-size="10" fill="{COPPER}" text-anchor="middle">{label}</text>')
    for table in LAYOUT:
        x, y, right, bottom = geometry(table)
        columns = list(Base.metadata.tables[table].columns)
        parts.append(f'<rect x="{x}" y="{y}" width="{WIDTH}" height="{bottom - y}" rx="8" fill="#ffffff" '
                     f'stroke="{FOREST}" stroke-width="1.4"/>')
        parts.append(f'<path d="M{x},{y + HEADER} h{WIDTH} v-{HEADER - 8} a8,8 0 0 0 -8,-8 h-{WIDTH - 16} '
                     f'a8,8 0 0 0 -8,8 z" fill="{FOREST}"/>')
        parts.append(f'<text x="{x + 12}" y="{y + 20}" font-size="12.5" font-weight="700" fill="#ffffff">'
                     f'{table}</text>')
        for index, column in enumerate(columns):
            top = y + HEADER + ROW * index + 13
            key = 'PK' if column.primary_key else ('FK' if column.foreign_keys else '')
            colour = COPPER if key else '#8a8a80'
            parts.append(f'<text x="{x + 10}" y="{top}" font-size="9.5" font-weight="700" fill="{colour}">{key}</text>')
            parts.append(f'<text x="{x + 34}" y="{top}" font-size="11" fill="{INK}">{column.name}</text>')
            parts.append(f'<text x="{right - 10}" y="{top}" font-size="10" fill="#8a8a80" text-anchor="end">'
                         f'{str(column.type)[:18]}</text>')
    parts.append('</svg>')
    target = Path(ROOT) / 'docs' / 'ER-DIAGRAM.svg'
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text('\n'.join(parts), encoding='utf-8')
    print(f'Wrote {target}')


if __name__ == '__main__':
    main()
