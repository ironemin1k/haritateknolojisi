"""Measure packed textures and validate mip footprints in a MAESTRAL world."""
from argparse import ArgumentParser
from collections import defaultdict
from pathlib import Path
import csv
import hashlib
import json

# Block side and bytes per block in Wild::Impl::upload.
FORMATS = {'bc4-r-unorm': (4, 8), 'bc5-rg-unorm': (4, 16),
           'bc7-rgba-unorm': (4, 16), 'bc7-rgba-unorm-srgb': (4, 16),
           'rgba8unorm': (1, 4)}
PACKS = ('land', 'maps', 'pastures', 'plants', 'scans', 'sites')


def inventory(folder):
    seen = defaultdict(list)
    for pack in PACKS:
        binary = folder / (pack + '.bin')
        end = binary.stat().st_size
        meta = json.loads(binary.with_suffix('.json').read_text(encoding='utf-8'))
        with binary.open('rb') as data:
            for name, tex in meta['textures'].items():
                side, unit = FORMATS[tex['format']]
                w, h = tex['w'], tex['h']
                layers, mips = tex['layers'], tex['mips']
                label = f'{pack}.{name}'
                if min(w, h, layers, mips) < 1 or mips > max(w, h).bit_length():
                    raise ValueError(f'{label}: invalid dimensions or mip count')
                if len(tex['levels']) != layers:
                    raise ValueError(f'{label}: invalid layer count')
                total = 0
                for index, chain in enumerate(tex['levels']):
                    if len(chain) != mips:
                        raise ValueError(f'{label}[{index}]: incomplete mip chain')
                    # Compare whole mip chains. A repeated, flat normal map can
                    # be intentional when layers share the colour atlas indices.
                    digest = hashlib.sha256()
                    for level, (offset, size) in enumerate(chain):
                        cols = (max(1, w >> level) + side - 1) // side
                        rows = (max(1, h >> level) + side - 1) // side
                        if offset < 0 or size != cols * rows * unit or offset + size > end:
                            raise ValueError(f'{label}[{index}], mip {level}: invalid range')
                        total += size
                        data.seek(offset)
                        remaining = size
                        while remaining:
                            chunk = data.read(min(remaining, 1024 * 1024))
                            if not chunk:
                                raise ValueError(f'{label}[{index}]: truncated mip {level}')
                            digest.update(chunk)
                            remaining -= len(chunk)
                    seen[(tex['format'], w, h, digest.digest())].append(f'{label}[{index}]')
                yield dict(pack=pack, texture=name, format=tex['format'], width=w, height=h,
                           layers=layers, mip_levels=mips, bytes=total, MiB=round(total / 2**20, 3))
    repeated = [labels for labels in seen.values() if len(labels) > 1]
    print('Identical layer chains:', len(repeated))
    for labels in repeated:
        print('  ', ', '.join(labels))


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path, nargs='?', default=Path('bin/data/wild'))
    parser.add_argument('--csv', type=Path)
    opts = parser.parse_args()
    rows = list(inventory(opts.folder))
    layers = sum(r['layers'] for r in rows)
    mips = sum(r['layers'] * r['mip_levels'] for r in rows)
    size = sum(r['bytes'] for r in rows)
    print(f'{len(rows)} textures, {layers} layers, {mips} mip ranges, {size / 2**20:.2f} MiB of packed texels')
    for r in sorted(rows, key=lambda row: -row['bytes']):
        print(f"{r['MiB']:8.3f} MiB  {r['pack']}.{r['texture']}")
    if opts.csv:
        with opts.csv.open('x', encoding='utf-8', newline='') as out:
            writer = csv.DictWriter(out, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
