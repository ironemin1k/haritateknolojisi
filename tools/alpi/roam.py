"""Track list for Maestral.exe --roam: every off-road track, those from the valley with their way in.   py -3.12 tools/alpi/roam.py WORK out.txt"""
import json, sys, numpy as np
W = sys.argv[1]; Q = json.load(open(W + '/routes.json')); R = {t['name']: np.array(t['points'])[:, [0, 2]] for t in Q['tracks']}; K = {l['name']: np.array(l['points'])[:, [0, 2]] for l in Q['links']}
def line(n, k, hour, sky, sp, sec, shots, link=False):
    q = R[k]
    if link: q = np.r_[K[k], q] if np.hypot(*(K[k][-1] - q[0])) < np.hypot(*(K[k][-1] - q[-1])) else np.r_[K[k], q[::-1]]
    d = np.r_[0, np.cumsum(np.hypot(*np.diff(q, axis=0).T))]; s = np.arange(0, d[-1], 4.); q = np.c_[np.interp(s, d, q[:, 0]), np.interp(s, d, q[:, 1])]
    sec = int(max(sec, s[-1] / 4.5 + 60))          # long enough to reach the far end
    return f'{n} {hour} {sky} {sp} {sec} {shots} ' + ' '.join(f'{v:.1f}' for v in q.ravel())
T = [('mezzo', 'Srednji prijevoj', 10, 1, 12, 640, 7, 1), ('torre', 'Velika kula', 16.5, 1, 12, 380, 5), ('capo', 'Ponentski rt', 18.6, 1, 15, 90, 2), ('cengia', 'Visoka polica', 9, 1, 12, 440, 5), ('lungo', 'Krug oko Dugog jezera', 11, 1, 14, 240, 4),
     ('bianca', 'Bijeli vrh', 9.5, 1, 12, 540, 6), ('tramonto', 'Zalazni vrh', 17.8, 1, 12, 560, 6), ('falco', 'Sokolov greben', 7.6, 1, 12, 640, 6), ('levante', 'Levantska glava', 14, 1, 14, 640, 6), ('alta', 'Visoki put', 12, 1, 17, 480, 6),
     ('vlunga', 'Duga draga', 9, 1, 16, 480, 5), ('fosca', 'Tamna draga', 8, 1, 16, 480, 6), ('selle', 'Ponentsko sedlo', 15, 1, 14, 640, 6, 1), ('sella2', 'Levantsko sedlo', 16, 1, 13, 640, 6, 1), ('costa1', 'Ponentska obala', 17, 1, 13, 400, 4, 1),
     ('costa2', 'Levantska obala', 7, 1, 13, 400, 4, 1), ('rosso', 'Crveni zub', 17, 1, 12, 560, 5), ('corno', 'Zlatni rog', 13, 1, 12, 240, 3), ('alba', 'Zorin vrh', 6.6, 1, 12, 500, 5), ('belv', 'Lijepi pogled', 18.2, 1, 12, 240, 4), ('pponente', 'Ponentska glava', 12, 1, 12, 260, 3), ('vento', 'Vjetreni vrh', 15.5, 1, 12, 400, 4)]
open(sys.argv[2], 'w').write('\n'.join(line(*t) for t in T))
