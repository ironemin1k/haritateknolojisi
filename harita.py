"""MAESTRAL harita çalışma klasörünü hazırla ve denetle. Python 3.12."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from urllib.request import urlopen
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent
KARTA = ROOT / 'tools/karta'
WILD = ROOT / 'bin/data/wild'
CACHE = ROOT / 'cache'
URL = 'https://github.com/ironemin1k/haritateknolojisi/releases/download/harita-v1/'
PACKS = json.loads((ROOT / 'tools/packages.json').read_bytes())
TESTS = ('sites', 'pag', 'pastures', 'portals', 'streets', 'tunnel_floor', 'termini', 'drape')


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def download(name):
    meta = PACKS[name]
    CACHE.mkdir(exist_ok=True)
    archive = CACHE / (name + '.zip')
    if archive.exists():
        if digest(archive) != meta['sha256']:
            raise SystemExit(f'Önbellekteki dosya beklenen paketle eşleşmiyor. Kontrol edin → {archive}')
        return archive
    parts = []
    for index, (filename, sha) in enumerate(meta['parts'].items(), 1):
        part = CACHE / filename
        parts.append(part)
        if part.is_file() and digest(part) == sha:
            continue
        print(f'[{index}/{len(meta["parts"])}] {filename}', flush=True)
        tmp = CACHE / (filename + '.part')
        with urlopen(URL + filename, timeout=120) as response, tmp.open('wb') as stream:
            shutil.copyfileobj(response, stream, 1024 * 1024)
        if digest(tmp) != sha:
            raise SystemExit(f'İndirilen parça hatalı. Tekrar çalıştırın → {filename}')
        tmp.replace(part)
    staging = archive.with_suffix('.zip.part')
    with staging.open('wb') as stream:
        for part in parts:
            with part.open('rb') as src:
                shutil.copyfileobj(src, stream, 1024 * 1024)
    if digest(staging) != meta['sha256']:
        raise SystemExit('Birleştirilmiş paketin SHA-256 kontrolü başarısız.')
    staging.replace(archive)
    for part in parts:
        part.unlink()
    return archive


def install(name, target):
    dest = target or (WILD if name == 'wild' else ROOT / 'inputs/drvo')
    stems = 'plants sites' if name == 'drvo' else 'land maps pastures plants roads scans sites skyline woods'
    expected = {f'{s}.{ext}' for s in stems.split() for ext in ('bin', 'json')}
    dest.mkdir(parents=True, exist_ok=True)
    with ZipFile(download(name)) as archive, TemporaryDirectory(dir=dest) as tmp:
        if set(archive.namelist()) != expected:
            raise SystemExit('Beklenmeyen paket içeriği.')
        # Önce tüm girdileri karşılaştır. Bir fark varsa hiçbir dosyaya dokunma.
        new = []
        for filename in sorted(expected):
            path = Path(archive.extract(filename, tmp))
            existing = dest / 'izvor' / filename                    # kaya komutu dokunduğu dosyaların aslını burada saklar
            if not existing.exists():
                existing = dest / filename
            if existing.exists():
                if digest(existing) != digest(path):
                    raise SystemExit(f'{existing} değiştirilmiş. Temiz bir kopya için --hedef work/orijinal kullanın.')
            else:
                new.append(path)
        for path in new:
            path.rename(dest / path.name)
    print(f'{len(expected)} dosya doğrulandı. {len(new)} dosya eklendi → {dest}')


def run(script, *args):
    subprocess.run([sys.executable, KARTA / script, *args], check=True,
                   env={**os.environ, 'PYTHONUTF8': '1'})


def rocks():
    """Poly Haven'ın CC0 taramalarından kaya duvarları, karst zemini, asfalt, yapraklar, ağaçlar ve otlar. Dünyanın özgün dosyaları izvor/ klasöründe kalır, komut tekrar çalıştırılabilir."""
    scans = ROOT / 'inputs/litice'
    run('litice.py', WILD, scans)
    run('tlo.py', WILD, scans)
    run('lisce.py', WILD, ROOT / 'inputs/lisce')
    run('krosnje.py', WILD)
    run('stabla.py', WILD, ROOT / 'inputs/stabla', ROOT / 'inputs/lisce')
    run('trave.py', WILD, ROOT / 'inputs/stabla')
    run('daleke.py', WILD)


def shaders():
    # Ana oyundaki WildShaders hedefine eşdeğer çevre dosyaları.
    source = (ROOT / 'generators/core/surfaces.js').read_text(encoding='utf-8')
    parts = []
    for key in ('lattice', 'pavement'):
        match = re.search(r'export const ' + key + r' = [^`]*`([^`]+)`', source)
        if not match:
            raise SystemExit(f'surfaces.js içinde {key} bulunamadı.')
        parts.append(match[1])
    out = WILD / 'shaders'
    out.mkdir(parents=True, exist_ok=True)
    for shader in (ROOT / 'shaders').glob('*.wgsl'):
        shutil.copyfile(shader, out / shader.name)
    (out / 'drainage.wgsl').write_text(''.join(s + '\n' for s in parts), encoding='utf-8', newline='\n')
    print(f'Çevre gölgelendiricileri hazır → {out}')


def main():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(encoding='utf-8')
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    fetch = commands.add_parser('indir', help='Doğrulanmış dünya veya ağaç girdilerini kur')
    fetch.add_argument('paket', choices=PACKS, nargs='?', default='wild')
    fetch.add_argument('--hedef', type=Path, help='Alternatif kurulum klasörü')
    commands.add_parser('onizle', help='16 m çözünürlüklü arazi önizlemesi üret')
    commands.add_parser('kaya', help='Taranmış kaya duvarlarını, karst zeminini, asfaltı, yaprakları, ağaçları ve otları indirip dünyaya işle (yaklaşık 2,5 GB indirir)')
    commands.add_parser('sastav', help='Kaya duvarlarını, kaya öbeklerini, orman altını ve orman kenarlarını kur. Hazır dünyaya yalnızca sastav.bin ve sastav.json ekler')
    commands.add_parser('shader', help='Çevre WGSL dosyalarını ve drainage.wgsl dosyasını hazırla')
    test = commands.add_parser('test', help='Paketlenmiş harita üzerinde geometri ve bitki kontrollerini çalıştır')
    test.add_argument('klasor', type=Path, nargs='?', default=WILD)
    args = parser.parse_args()
    if args.command == 'indir':
        install(args.paket, args.hedef)
    elif args.command == 'onizle':
        run('compose.py', ROOT / 'work/preview', '16')
        print(ROOT / 'work/preview/base.png')
    elif args.command == 'shader':
        shaders()
    elif args.command == 'kaya':
        if not (WILD / 'scans.bin').is_file():
            raise SystemExit('Önce harita.py indir komutunu çalıştırın.')
        rocks()
    elif args.command == 'sastav':
        if not (WILD / 'pastures.bin').is_file():
            raise SystemExit('Önce harita.py indir komutunu çalıştırın.')
        run('sastav.py', WILD)
        run('check_sastav.py', WILD)
    else:
        if not (args.klasor / 'sites.bin').is_file():
            raise SystemExit('Önce harita.py indir komutunu çalıştırın veya paket klasörünü belirtin.')
        for name in TESTS:
            print(f'--- {name} ---', flush=True)
            run('check_' + name + '.py', args.klasor)
        composed = (args.klasor / 'sastav.json').is_file()
        if composed:
            print('--- sastav ---', flush=True)
            run('check_sastav.py', args.klasor)
        print(f'{len(TESTS) + composed} kontrol geçti.')


if __name__ == '__main__':
    main()
