"""Run after pack and gradnja. Build in an independent staging directory.
Usage: py -3.12 tools/karta/finish_world.py source-wild output-directory
The output holds the five replacements plus the unchanged land metadata used to read them.
"""
from pathlib import Path
import os,sys,shutil
# Tiny 64x64 repair tiles cost much more to dispatch than to compress.
# Choose the thread count before importing the BC kernels.
if __name__=='__main__':os.environ.setdefault('NUMBA_NUM_THREADS','1')
from survey_detail import Survey, Masonry
from tube_detail import tunnels
from street_detail import streets, frontages
from junctions import roadbed, markings
from urban_tiles import towns
from deck_detail import decks
from median_detail import interchanges

def finish(src,dst):
    if src.resolve()==dst.resolve(): raise ValueError('Use an independent staging directory')
    dst.mkdir(exist_ok=True,parents=True)
    s=Survey(src)
    if s.sites.get('streetDetail'): raise ValueError('Already finished. Use the original packed survey.')
    roadbed(s,dst)
    m=Masonry(s)
    cuts=interchanges(m)
    tunnels(m)
    walks=streets(m)
    frontages(m)
    # Decode the original building faces before deck stitching replaces
    # the first/index ranges of some of the long-distance batches.
    from quays import detail
    from terraces import place
    place(m)
    detail(m)
    decks(m)
    from shore_guards import shores
    shores(m)
    markings(s,dst,walks,cuts)
    towns(s,dst,m.emitters)
    s.sites['streetDetail']=1
    m.save(dst)
    # Grade the final, quantised landing after the bridge seam has been stitched.
    from junction_seams import finish as finish_junctions
    shutil.copyfile(src/'land.json',dst/'land.json')
    finish_junctions(dst)
    from tunnel_floor import finish as fit_tunnels
    fit_tunnels(dst)

if __name__=='__main__':
    finish(*map(Path,sys.argv[1:3]))

