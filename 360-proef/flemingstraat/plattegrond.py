"""Plattegrond uit het model: snijdt alle vlakken op een hoogte door. Bruikbaar voor elk SketchUp-model.
snede(model.json, z, venster) geeft lijnstukken [(x1,y1,x2,y2,materiaal,pad)] in meters."""
import json, numpy as np
def snede(bestand, z, venster):
    d = json.load(open(bestand)); M = np.array(d['tr']['Appartementengebouw'], float).reshape(4, 4).T; M[:3, 3] *= .0254; I = np.linalg.inv(M); uit = []
    for s, p, m, o, h in d['vlakken']:
        if s != 'D': continue
        ringen = [(np.c_[np.array(r), np.ones(len(r))] @ I.T)[:, :3] for r in [o] + h]
        a = ringen[0]
        if a[:, 2].min() > z or a[:, 2].max() < z or a[:, 0].max() < venster[0] or a[:, 0].min() > venster[2] or a[:, 1].max() < venster[1] or a[:, 1].min() > venster[3]: continue
        pt = []
        for r in ringen:
            for q, w in zip(r, np.roll(r, -1, 0)):
                if (q[2] - z) * (w[2] - z) < 0: pt.append((q + (w - q) * (z - q[2]) / (w[2] - q[2]))[:2])
        if len(pt) < 2: continue
        pt = np.array(pt); as_ = np.argmax(np.ptp(pt, 0)); pt = pt[np.argsort(pt[:, as_])]
        uit += [(*pt[i], *pt[i + 1], m, d['pad'][str(p)]) for i in range(0, len(pt) - 1, 2)]
    return uit
