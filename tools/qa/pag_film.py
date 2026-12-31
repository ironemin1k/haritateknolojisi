"""Write the reproducible 18 s D106 drive for the --festival runner.
From the game directory: py -3.12 tools/qa/pag_film.py bin/tests/pag-trip.fst
"""
from pathlib import Path
import sys

CUTS={
    0:'-3522 13 -971 -3672.73 24 -1063.25 54 0',
    69:'',
    180:'-3634 77 -1228 -3586 35 -1168 58 0',
    276:'',
    369:'-3757.7 37.54 -972.13 -3726 36.92 -1004 56 0',
    450:''
}

def script():
    yield from """save tests/pag-trip-slot.json
window 1600 900
upscale none 0
lang tr
roam
testtraffic 0
drive 11
view 0
clean 1
set music 0
hour 18.57 1
road pag:366 0 1""".splitlines()
    yield 'lens '+CUTS[0]
    yield 'render .50'
    yield 'cruise pag:360 pag:1270'
    yield 'surface'
    yield 'listen pag-trip-sound'
    for i in range(540):
        if i in CUTS and i:
            yield ('lens '+CUTS[i]).strip()
            yield 'surface'
        yield 'run .016666667'
        yield 'nextframe pag-trip-%03d'%i
    yield 'listen'
    yield 'surface'

if __name__=='__main__':
    Path(sys.argv[1]).write_text('\n'.join(script())+'\n',encoding='ascii')
