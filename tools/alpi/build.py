"""The mountains from nothing to bin/data/wild, step by step.
   py -3.12 tools/alpi/build.py WORK [first step] [last step]     from the project folder; the game must not be running
   Needs numpy, scipy, numba, torch with CUDA, opencv, Pillow, moderngl, scikit-image, node and Blender (variable BLENDER).
   Steps: scans lods shape tracks valley ground plants pack install"""
import os, shutil, subprocess, sys
W = os.path.abspath(sys.argv[1]).replace('\\', '/'); STEPS = 'scans lods shape tracks valley ground plants pack install'.split()
first = STEPS.index(sys.argv[2]) if len(sys.argv) > 2 else 0; last = STEPS.index(sys.argv[3]) if len(sys.argv) > 3 else len(STEPS) - 1
HERE = 'tools/alpi'; OUT = W + '/out'; NEW = W + '/new'; S = W + '/dl'; BLENDER = os.environ.get('BLENDER', 'blender')
SMALL = 'fir_tree_01 pine_tree_01 jacaranda_tree'.split()
MODELS = 'boulder_01 celandine_01 dandelion_01 dead_tree_trunk_02 fern_02 fir_sapling flower_heliophila flower_ursinia grass_medium_01 grass_medium_02 island_tree_01 island_tree_02 mountainside '\
    'namaqualand_boulder_02 namaqualand_boulder_03 namaqualand_cliff_01 namaqualand_cliff_02 nettle_plant othonna_cerarioides periwinkle_plant pine_sapling_small rock_face_01 rock_face_02 '\
    'rock_moss_set_01 rock_moss_set_02 searsia_burchellii searsia_lucida shrub_03 tree_small_02 tree_stump_01 weed_plant_02 wild_rooibos_bush'.split()
GROUND = 'aerial_grass_rock aerial_rocks_02 cliff_side forrest_ground_01 ganges_river_pebbles gray_rocks leafy_grass leaves_forest_ground marble_cliff_03 mud_forest rock_boulder_dry rock_face_03 '\
    'rocks_ground_05 rocky_trail snow_02 withered_grass'.split()
WALLS = 'bark_brown_02 castle_wall_slates clay_roof_tiles_02 rock_wall_10 rusty_metal_02 weathered_brown_planks white_sandstone_blocks_02'.split()


def run(*a, **k):
    print('>', *a, flush=True); subprocess.run([str(v) for v in a], check=True, **k)


def py(name, *a): run(sys.executable, f'{HERE}/{name}.py', *a)


def scans():
    py('fetch', S + '/models', '1k', *SMALL); py('fetch', S + '/models', '2k', *MODELS); py('fetch', S + '/tex', 'tex', *GROUND); py('fetch', S + '/build', 'tex', *WALLS)


def lods():
    py('lods', W)
    for k in range(1, 6): run(BLENDER, '-b', '--factory-startup', '--disable-autoexec', '-P', f'{HERE}/simplify.py', '--', S + '/models', W + '/lod', f'{W}/j{k}.json')


def shape():
    run('node', f'{HERE}/survey.mjs', OUT)
    for stage in ('far', 'massif', 'detail'): py('relief', OUT, stage)


def tracks(): py('routes', OUT)


def valley(): os.makedirs(OUT + '/survey', exist_ok=True); run(os.path.abspath('bin/Maestral.exe'), '--survey', OUT + '/survey'); py('dress', OUT)


def ground():
    py('finish', OUT, NEW)
    for step in ('crags', 'links', 'seam', 'regrade', 'berms', 'banks', 'clearings', 'streams'): py(step, OUT)
    py('roam', OUT, W + '/roam.txt')


def plants(): run(sys.executable, '-I', f'{HERE}/plants.py', os.path.abspath(HERE), S + '/models', W + '/lod', NEW); py('pack_ground', OUT, S + '/tex', NEW, 'scans')


def pack(): py('pack_ground', OUT, S + '/tex', NEW, 'land', 'maps'); py('sites', OUT, S + '/build', NEW); py('chart', OUT, NEW); py('woods', OUT, NEW); run('node', f'{HERE}/skylib.mjs', NEW + '/sky.wgsl')


def install():
    os.makedirs('bin/data/wild/shaders', exist_ok=True)
    for f in os.listdir(NEW):
        if f.endswith(('.bin', '.json', '.wgsl')) or f == 'chart.png': shutil.copy2(f'{NEW}/{f}', 'bin/data/wild')
    for f in os.listdir('shaders'): shutil.copy2('shaders/' + f, 'bin/data/wild/shaders')


for d in (OUT, NEW, S, W + '/lod'): os.makedirs(d, exist_ok=True)
for step in STEPS[first:last + 1]: globals()[step]()
