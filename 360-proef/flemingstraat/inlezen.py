"""python3 inlezen.py <resultaat van de SketchUp-export> <uitvoer.json>: vlakken in meters per materiaal en pad."""
import json, sys
t = open(sys.argv[1]).read(); i = t.index('{'); d = json.JSONDecoder().raw_decode(t[i:])[0]; r = d.get('result', d)
mat, pad, vl = {}, {}, []
for l in r['data'].split('\n'):
    p = l.split('|')
    if p[0] == 'M': mat[p[1]] = [[int(v) for v in p[2].split(',')], p[3] == 'T']
    elif p[0] == 'P': pad[int(p[1])] = '|'.join(p[2:])
    else:
        f = lambda s: [[int(a) / 1000 for a in s.split(',')[k:k + 3]] for k in range(0, len(s.split(',')), 3)]
        vl.append([p[0], int(p[1]), p[2], f(p[3]), [f(h) for h in p[4].split(';') if h]])
json.dump(dict(tr=r['tr'], mat=mat, pad=pad, vlakken=vl), open(sys.argv[2], 'w')); print(len(vl), 'vlakken', len(mat), 'materialen', r['tr'])
