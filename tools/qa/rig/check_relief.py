"""Do the tyres stand on what is seen? src/relief.cpp repeats raised() of shaders/relief.wgsl on the processor. This builds it alone, asks both for
the same 4096 places round the eye of every scene and compares. Needs g++ with the headers of glm and nlohmann-json, and the rig (README).
   python tools/qa/rig/check_relief.py [WORLD] [scene ...]"""
from pathlib import Path
import json, os, shutil, subprocess, sys, tempfile
import numpy as np

HERE = Path(__file__).resolve().parent; HOME = HERE.parents[2]; DATA = HOME / 'bin/data/wild'


def main(world=None, *scenes):
    world = Path(world or DATA).resolve()
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        for f in [*(HERE / 'relief').iterdir(), *(HOME / 'src' / n for n in ('relief.cpp', 'relief.h', 'blocks.h'))]: shutil.copy2(f, t)
        subprocess.run(['g++', '-std=c++20', '-O2', '-Wall', '-Wno-unused-function', 'relief.cpp', 'main.cpp', '-o', 'probe'], cwd=t, check=True)
        for part in ('land', 'maps', 'scans'):
            for end in ('json', 'bin'): os.symlink(next(d / f'{part}.{end}' for d in (world, DATA) if (d / f'{part}.{end}').exists()), t / f'{part}.{end}')
        subprocess.run(['node', HERE / 'render.mjs', t / 'out', '--dunya', world, '--olc', t / 'gpu.json', *scenes], cwd=HOME, check=True, stdout=subprocess.DEVNULL)
        for name, a in json.loads((t / 'gpu.json').read_text()).items():
            a = np.array(a).reshape(-1, 8); dry = a[:, 3] < .04; a = a[dry]; text = '\n'.join(f'{x:.6f} {y:.6f} {z:.6f}' for x, y, z in a[:, :3])
            b = np.array(subprocess.run([t / 'probe'], cwd=t, input=text, capture_output=True, text=True, check=True).stdout.split(), float).reshape(-1, 4)
            lift = a[:, 5] - a[:, 1]; off = np.linalg.norm(a[:, 4:7] - b[:, 1:], axis=1); print(f'{name:8} raised by {lift.min():.2f} to {lift.max():.2f} m, tyres and picture apart: middle {np.median(off) * 1000:.1f} mm, 99 % {np.percentile(off, 99) * 1000:.0f} mm'); assert np.median(off) < .005 and np.percentile(off, 99) < .25, name      # on walls the two toss their dice with a hair's difference


if __name__ == '__main__': main(*sys.argv[1:])
