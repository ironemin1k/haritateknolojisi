"""Survey a finished map at the world-test spacing and on a finer grid.

Report differences from the banked road design. A large difference at a
crossing is a review location, not proof of a hole or a blocked lane.
"""
import argparse
import csv
from pathlib import Path

import numpy as np

from check_junction_seams import floor_at, supporting_slabs
from check_shelves import height, shelves
from paved_crossings import ground_stations, strip
from survey_detail import Survey

HEADER = [
    'Yol kodu', 'Yol adı', 'Eski yarış yolu (1 = evet)', 'Zemin',
    'İstasyon sayısı', 'Yatay uzunluk (m)', 'Köprü açıklıkları', 'Tüneller',
    'Standart tarama noktaları', '22 cm üstünde', '35 cm altında',
    'Alçak noktalardan tabliye destekli', 'Sık tarama noktaları',
    'Sık tarama mutlak fark p95 (mm)', 'Sık tarama en büyük sapma (işaretli mm)',
    'En büyük sapma istasyonu (m)', 'X (m)', 'Z (m)'
]


def inspect_road(s, name, profiles, slabs):
    w = s.ways[name]
    line = s.lines[name]
    length = np.linalg.norm(np.diff(line[:, [0, 2]], axis=0), axis=1).sum()
    tunnels = sum(bool(kind) for kind, _, _ in w['spans'])
    # src/world_test.h probes five tracks at odd metres outside nominal
    # spans. Some deck triangles continue past the nominal span boundary.
    pos = np.arange(.5, len(line) - 1.5)
    for _, start, end in w['spans']:
        pos = pos[(pos < start) | (pos > end)]
    xz, grade = strip(s, name, pos, np.linspace(-.9, .9, 5))
    gap = height(s, xz, profiles) - grade
    high = gap > .22
    low = gap < -.35
    supported = 0
    if name in slabs:
        for i, lane in zip(*np.where(low)):
            hit = floor_at(slabs[name], xz[i, lane])
            supported += int(np.any(abs(hit - grade[i, lane]) < .20))

    # Probe midway between half-metre boundaries. Here exclude the full
    # built deck, including the extension of one station at each landing.
    at = np.arange(.125, len(line) - 1, .25)
    at = at[ground_stations(w, at)]
    row = [
        name, w['label'], int(w['old']), 'Stabilize' if w['kind'] == 5 else 'Asfalt',
        len(line), round(float(length), 2), len(w['spans']) - tunnels, tunnels,
        gap.size, int(high.sum()), int(low.sum()), supported, len(at) * 9
    ]
    if not len(at):
        return row + [None] * 5
    points, target = strip(s, name, at, np.linspace(-.9, .9, 9))
    mm = 1000. * (height(s, points, profiles) - target)
    i, lane = np.unravel_index(abs(mm).argmax(), mm.shape)
    return row + [
        round(float(np.percentile(abs(mm), 95)), 2), round(float(mm[i, lane]), 2),
        float(at[i] * 2.), *np.round(points[i, lane], 2).tolist()
    ]


def report(folder, output):
    survey = Survey(folder)
    profiles = shelves(survey)
    slabs = supporting_slabs(survey)
    rows = [inspect_road(survey, name, profiles, slabs) for name in survey.ways]
    rows.sort(key=lambda row: -abs(row[14] or 0))
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open('x', encoding='utf-8-sig', newline='') as stream:
        writer = csv.writer(stream, delimiter=';')
        writer.writerow(HEADER)
        writer.writerows(rows)
    print('Roads', len(rows), 'fine samples', sum(row[12] for row in rows), output)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    report(args.folder, args.output)
