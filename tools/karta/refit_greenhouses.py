"""Extend greenhouse draw reach for valley vistas and build multi-bay
Mediterranean greenhouse complexes across Sinjsko polje & upland karst polja.

Run:
  py -3.12 tools/karta/refit_greenhouses.py bin/data/wild "kullanıcı tarafından silinecek/faz1-ufuk/staged_sites"
"""
import json
import math
import shutil
import sys
from pathlib import Path
import numpy as np
from scipy.spatial import cKDTree

from survey_detail import Survey, Masonry, terrain, side
from thin_panels import SitePack, scan
from kit import Site, PAINT, IRON, PLANK, CONCRETE, lathe


def build_complex(s, m, p, y_min, yaw, spans, half_len, has_tank, rng):
    """Multi-span connected Dalmatian / Sinjsko polje greenhouse complex."""
    site = Site(float(p[0]), float(y_min - 0.18), float(p[1]), float(yaw), reach=9200.0)
    along = np.array([math.cos(-yaw), math.sin(-yaw)], float)
    across = side(along)

    span_w = 6.2
    half_w = span_w * 0.5
    eave_h = 2.15
    arch_rise = 1.55
    offsets = [(k - 0.5 * (spans - 1)) * span_w for k in range(spans)]
    film_tint = (0.86 + rng.uniform(-0.02, 0.03), 0.94, 0.96)
    gable_tint = (0.72, 0.82, 0.84)
    steel_tint = (0.78, 0.83, 0.85)

    # Low concrete perimeter foundation plinth
    total_half_z = 0.5 * spans * span_w
    for z_edge in (-total_half_z, total_half_z):
        site.box(0.0, 0.16, z_edge, half_len + 0.08, 0.18, 0.11, CONCRETE, (0.88, 0.87, 0.84))
    for x_edge in (-half_len, half_len):
        site.box(x_edge, 0.16, 0.0, 0.11, 0.18, total_half_z + 0.08, CONCRETE, (0.88, 0.87, 0.84))

    hoop_xs = np.linspace(-half_len, half_len, max(7, int(round(2 * half_len / 2.5)) + 1))

    for idx, dz in enumerate(offsets):
        # Outer vertical sidewalls only on exterior spans (connected multi-span interior gutters!)
        if idx == 0:
            site.quad(
                (-half_len, 0.28, dz - half_w),
                (half_len, 0.28, dz - half_w),
                (half_len, eave_h, dz - half_w),
                (-half_len, eave_h, dz - half_w),
                PAINT, film_tint,
            )
        if idx == spans - 1:
            site.quad(
                (half_len, 0.28, dz + half_w),
                (-half_len, 0.28, dz + half_w),
                (-half_len, eave_h, dz + half_w),
                (half_len, eave_h, dz + half_w),
                PAINT, film_tint,
            )

        # Vaulted multi-bay roof film + raised ridge ventilation strip
        arch = [(half_w * math.cos(t), eave_h + arch_rise * math.sin(t)) for t in np.linspace(0.0, math.pi, 9)]
        for (a, b), (c, d) in zip(arch[:-1], arch[1:]):
            site.quad(
                (-half_len, b, dz + a),
                (half_len, b, dz + a),
                (half_len, d, dz + c),
                (-half_len, d, dz + c),
                PAINT, film_tint,
            )
        # Raised ridge vent flap catching sunlight along the crown
        vent_y = eave_h + arch_rise + 0.14
        site.quad(
            (-half_len + 0.6, eave_h + arch_rise - 0.04, dz + 0.36),
            (half_len - 0.6, eave_h + arch_rise - 0.04, dz + 0.36),
            (half_len - 0.6, vent_y, dz + 0.02),
            (-half_len + 0.6, vent_y, dz + 0.02),
            PAINT, (0.90, 0.96, 0.98),
        )

        # Valley gutter beam between connected spans
        if idx < spans - 1:
            site.box(0.0, eave_h - 0.03, dz + half_w, half_len + 0.05, 0.055, 0.08, IRON, steel_tint)

        # End gable walls + twin sliding service doors + structural purlins
        for end in (-half_len, half_len):
            pts_wall = [
                (end, 0.28, dz - half_w),
                (end, eave_h, dz - half_w),
                (end, eave_h, dz + half_w),
                (end, 0.28, dz + half_w),
            ]
            site.quad(*(pts_wall if end < 0 else pts_wall[::-1]), PAINT, gable_tint)
            for (a, b), (c, d) in zip(arch[:-1], arch[1:]):
                tri = [(end, eave_h, dz + a), (end, b, dz + a), (end, d, dz + c), (end, eave_h, dz + c)]
                site.quad(*(tri if end > 0 else tri[::-1]), PAINT, gable_tint)
            # Sliding galvanized door frame + dark interior crop glimpse
            door_x = end + (0.045 if end > 0 else -0.045)
            site.box(door_x, 1.18, dz, 0.032, 1.02, 0.96, PLANK, (0.52, 0.64, 0.63))
            site.box(door_x + (0.02 if end > 0 else -0.02), 1.18, dz, 0.015, 1.06, 1.02, IRON, steel_tint)

        # Galvanized steel arch ribs & exterior stanchions
        for x0 in hoop_xs:
            hoop_pts = [(x0, b, dz + a) for a, b in arch]
            if idx == 0:
                hoop_pts = [*hoop_pts, (x0, 0.18, dz - half_w)]
            if idx == spans - 1:
                hoop_pts = [(x0, 0.18, dz + half_w), *hoop_pts]
            site.tube(hoop_pts, 0.042, IRON, 5, steel_tint, cap=False)

        pos = p + across * dz
        m.fixed_walls.append([
            float(pos[0]), float(site.o[1] + 1.82), float(pos[1]),
            float(half_len + 0.12), 1.85, float(half_w + 0.06), float(yaw),
        ])

    # Cylindrical irrigation buffer tank beside larger multi-bay complexes
    if has_tank:
        tx = half_len + 2.35
        tz = -total_half_z + 1.55
        lathe(
            site,
            [(0.01, 0.08), (1.35, 0.08), (1.38, 2.45), (1.30, 2.62), (0.01, 2.68)],
            IRON, sides=14, tint=(0.68, 0.77, 0.82), x=tx, z=tz,
        )
        t_pos = p + along * tx + across * tz
        m.fixed_walls.append([
            float(t_pos[0]), float(site.o[1] + 1.38), float(t_pos[1]),
            1.42, 1.40, 1.42, float(yaw),
        ])

    m.add(site)


def refit(src: Path, staged: Path):
    assert src.resolve() != staged.resolve(), "Staging directory must differ from source"
    staged.mkdir(parents=True, exist_ok=True)

    s = Survey(src)
    m = Masonry(s)
    m.revised = s.boxes.copy()
    m.extra_walls = []
    m.fixed_walls = []

    # 1. Extend draw reach on all 38 existing greenhouse chunks so valley overlooks never pop them out
    upgraded = 0
    existing_centres = []
    for c in m.chunks:
        if abs(c['reach'] - 2450.0) < 0.5:
            c['reach'] = 9200.0
            upgraded += 1
            existing_centres.append([c['centre'][0], c['centre'][2]])
    print(f"Upgraded reach 2450 -> 9200 on {upgraded} existing greenhouse chunks")

    # 2. Place multi-bay Mediterranean greenhouse complexes across Sinjsko polje & upland polja
    tex = json.loads((src / 'maps.json').read_text(encoding='utf8'))['give']
    dress = np.memmap(src / 'maps.bin', mode='r', offset=tex['data'][0], dtype='u1', shape=(4096, 5120, 4))
    roads = cKDTree(s.mark[:, [0, 2]])
    placed_xz = list(s.boxes[:, [0, 2]]) + existing_centres

    along = np.array([0.9130889, 0.4077605], float)
    across = side(along)
    yaw = -math.atan2(along[1], along[0])
    rng = np.random.default_rng(20261230)

    added_complexes = 0
    added_spans = 0
    blocks = cKDTree(np.asarray(placed_xz, float))

    for j in range(-336, 337):
        length = 84 + 12 * ((j * 7) % 6)
        for i in range(-101, 102):
            p = along * ((i + 0.5) * length - (j * 37) % 91) + across * ((j + 0.5) * 34.0)
            ix, iz = ((p - s.origin) / 4.0).astype(int)
            if not (14 < ix < 5106 and 14 < iz < 4082):
                continue
            code = int(dress[iz, ix, 2])
            if code not in (1, 2, 6):
                continue

            # Focus new multi-bay greenhouse complexes on Sinjsko polje & Livanjsko/upland polje
            in_sinj_polje = (700.0 < p[0] < 5100.0) and (-7850.0 < p[1] < -1900.0)
            in_levant_polje = (7250.0 < p[0] < 10120.0) and (-8120.0 < p[1] < -5700.0)
            if not (in_sinj_polje or in_levant_polje):
                continue

            prob = 0.24 if code == 2 else (0.085 if in_sinj_polje else 0.065)
            if rng.random() > prob:
                continue

            spans = int(rng.choice([3, 4, 5], p=[0.38, 0.42, 0.20]))
            half_len = float(rng.choice([11.5, 14.0, 16.5]))
            clear_r = max(34.0, half_len + spans * 3.1 + 12.0)

            rd_dist, rd_idx = roads.query(p)
            if rd_dist - float(s.mark[rd_idx, 5]) < clear_r:
                continue
            if blocks.query(p)[0] < clear_r + 24.0:
                continue

            # Verify entire footprint lies on flat agricultural ground
            footprint = np.array([
                p + a * along + b * across
                for a in (-half_len - 3.0, 0.0, half_len + 3.0)
                for b in (-spans * 3.2, 0.0, spans * 3.2)
            ])
            f_ij = ((footprint - s.origin) / 4.0).astype(int)
            if (f_ij[:, 0] < 8).any() or (f_ij[:, 0] >= 5112).any() or (f_ij[:, 1] < 8).any() or (f_ij[:, 1] >= 4088).any():
                continue
            y = terrain(s, footprint)
            if np.ptp(y) > 1.45 or y.min() < 1.5 or y.max() > 690.0:
                continue

            build_complex(
                s, m, p, float(y.min()), yaw,
                spans=spans,
                half_len=half_len,
                has_tank=(spans >= 4 and rng.random() < 0.65),
                rng=rng,
            )
            placed_xz.append([float(p[0]), float(p[1])])
            blocks = cKDTree(np.asarray(placed_xz, float))
            added_complexes += 1
            added_spans += spans
            if added_complexes >= 46:
                break
        if added_complexes >= 46:
            break

    print(f"Added {added_complexes} multi-bay greenhouse complexes ({added_spans} connected spans)")
    m.save(staged)

    # Audit staged pack: zero duplicate two-sided sheets & intact tail buffers
    check = Masonry(SitePack(staged))
    skip, _, _ = scan(check)
    assert not skip.any(), "Duplicate two-sided sheets detected!"
    orig = SitePack(src)
    for key in ('spots', 'streams', 'fallVertices', 'fallIndices', 'mist'):
        if orig.sites[key][1]:
            a = orig.view('sites', orig.sites[key], 'u1')
            b = check.s.view('sites', check.s.sites[key], 'u1')
            assert np.array_equal(a, b), f"Tail mismatch on {key}"
    print("Audit passed cleanly!")


if __name__ == '__main__':
    refit(Path(sys.argv[1]), Path(sys.argv[2]))
