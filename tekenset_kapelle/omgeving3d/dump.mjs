import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
import { MeshoptDecoder } from 'meshoptimizer';
import fs from 'fs';
await MeshoptDecoder.ready;
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ 'meshopt.decoder': MeshoptDecoder });
const doc = await io.read(process.argv[2]);
const out = [];
for (const node of doc.getRoot().listNodes()) {
  const mesh = node.getMesh(); if (!mesh) continue;
  const M = node.getWorldMatrix();
  for (const prim of mesh.listPrimitives()) {
    const pa = prim.getAttribute('POSITION'), fa = prim.getAttribute('_FEATURE_ID_0'), ia = prim.getIndices();
    const n = pa.getCount(), P = new Float64Array(n * 3), el = [0, 0, 0];
    for (let i = 0; i < n; i++) {
      pa.getElement(i, el); // dequantized if normalized
      const [x, y, z] = el;
      P[3*i]   = M[0]*x + M[4]*y + M[8]*z + M[12];
      P[3*i+1] = M[1]*x + M[5]*y + M[9]*z + M[13];
      P[3*i+2] = M[2]*x + M[6]*y + M[10]*z + M[14];
    }
    const F = []; const e1 = [0];
    for (let i = 0; i < n; i++) { fa.getElement(i, e1); F.push(e1[0]); }
    const I = ia ? Array.from(ia.getArray()) : [...Array(n).keys()];
    const mat = prim.getMaterial(); const col = mat ? mat.getBaseColorFactor() : null;
    out.push({ P: Array.from(P), F, I, col, mode: prim.getMode() });
  }
}
fs.writeFileSync(process.argv[3], JSON.stringify(out));
console.log(process.argv[2], out.map(o => [o.P.length/3, o.I.length/3, o.col]));
