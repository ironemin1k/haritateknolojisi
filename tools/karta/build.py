"""The whole country from the elevation data to the files of the game.
   py -3.12 tools/karta/build.py WORK [first step] [last step]        from the project folder; the game must not be running
WORK is a folder for some four gigabytes of intermediate results. The elevation tiles belong in tools/karta/dem, see dem.py."""
import sys, os, subprocess, shutil, time
here = os.path.dirname(os.path.abspath(__file__)); W = os.path.abspath(sys.argv[1]); OUT = W + '/new'; GAME = 'bin/data'; os.makedirs(OUT, exist_ok=True)
def py(name, *a): subprocess.run([sys.executable, f'{here}/{name}.py', *a], check=True, env={**os.environ, 'PYTHONIOENCODING': 'utf-8'})
def models():
    for e in ('bin', 'json'): shutil.copy(f'{GAME}/wild/plants.{e}', OUT) if not os.path.exists(f'{OUT}/plants.{e}') else None
def install():
    # Keep the raw pack independent so a partial rebuild or a repeated
    # install cannot duplicate the new geometry or smooth the terrain twice.
    finish=W+'/streetFinish'
    py('finish_world', OUT, finish)
    loops=W+'/hillRoads'
    py('hill_roads', finish, loops, OUT)
    east=W+'/eastA1'
    py('dalmatina', loops, east, OUT)
    ends=W+'/roadEnds'
    py('termini',east,ends,OUT)
    portals=W+'/portals'
    py('portal_finish',ends,portals)
    panels=W+'/panels'
    py('thin_panels',portals,panels)
    streets=W+'/streetscape'
    py('streetscape',ends,panels,streets)
    harbour=W+'/harbour'
    py('marina',ends,streets,harbour)
    for f in ('land', 'maps', 'roads', 'sites', 'woods'):
        for e in ('bin', 'json'):
            src=harbour if f=='sites' else streets if f=='land' or (f=='maps' and e=='bin') else portals if (f=='roads' and e=='bin') else ends
            shutil.copy(f'{src}/{f}.{e}', f'{GAME}/wild/')
    atlas=W+'/atlas'
    py('atlas_finish', GAME+'/wild',atlas,GAME+'/wild')
    shutil.copy(GAME+'/wild/roads.json',atlas+'/roads.json')
    py('check_atlas', GAME+'/wild',atlas)
    for name in ('land.bin','land.json','sites.bin','sites.json','roads.bin'):
        shutil.copy(atlas+'/'+name,GAME+'/wild/')
    pag=W+'/pagStructure'
    py('pag_structure',GAME+'/wild',pag)
    for name in ('sites.bin','sites.json','land.bin','land.json'):
        shutil.copy(pag+'/'+name,GAME+'/wild/')
    approach=W+'/d106'
    py('pag_approach',GAME+'/wild',approach)
    for name in ('sites.bin','sites.json','land.bin','land.json','roads.bin','roads.json','woods.bin'):
        shutil.copy(approach+'/'+name,GAME+'/wild/')
    py('skyline', GAME+'/wild')
    flowers=W+'/brnistra'
    py('brnistra',GAME+'/wild',flowers)
    for name in ('plants.bin','plants.json'):
        shutil.copy(flowers+'/'+name,GAME+'/wild/')
    py('grounding', GAME+'/wild')
    py('pastures', GAME+'/wild', GAME+'/wild')
    py('check_pastures', GAME+'/wild')
    py('sastav', GAME+'/wild')
    py('check_sastav', GAME+'/wild')
    ledges=W+'/ledges'
    py('bedding', GAME+'/wild',ledges)
    for name in ('sites.bin','sites.json'):
        shutil.copy(ledges+'/'+name,GAME+'/wild/')
    shoulder=W+'/shoulder'
    py('shoulder_beds',GAME+'/wild',shoulder)
    for name in ('sites.bin','sites.json'):
        shutil.copy(shoulder+'/'+name,GAME+'/wild/')
    py('check_pag', GAME+'/wild')
    py('check_decks', GAME+'/wild', '--lanes')
    py('check_sites', GAME+'/wild')
STEPS = dict(compose=lambda: py('compose', W),            # the regions of Croatia side by side, seams, straits
             land=lambda: py('land', W),                  # lakes at their real levels, erosion, two metre ground
             roads=lambda: py('roads', W),                # network.py and trails.py: motorway, coast road, passes, the race roads as they were
             mend=lambda: (py('mend', W), py('narrow', W), py('prune', W)),      # loops, junctions, one road over another; tight hairpins draw in
             earth=lambda: (py('earth', W), py('livada', W), py('dvorista', W)),      # cuts and banks, room under bridges, cover over tunnels; meadows and mud
             pack=lambda: py('pack', W, OUT, 'land', 'roads'),
             first=lambda: py('pack', W, OUT, 'maps'),    # the fields, which the walls follow
             gradnja=lambda: py('gradnja', W, OUT),       # bridges, tunnels, towns, falls, signs, walls
             maps=lambda: py('pack', W, OUT, 'maps'),     # once more: stone floors where the houses stand now
             woods=lambda: (models(), py('woods', W, OUT)),
             install=install,
             atlas=lambda: py('atlas', W, GAME))          # the chart of the festival
if __name__ == '__main__':
    names = list(STEPS); a = names.index(sys.argv[2]) if len(sys.argv) > 2 else 0; b = names.index(sys.argv[3]) if len(sys.argv) > 3 else len(names) - 1
    for n in names[a:b + 1]: t = time.time(); print('==', n, flush=True); STEPS[n](); print('==', n, round(time.time() - t), 's', flush=True)
