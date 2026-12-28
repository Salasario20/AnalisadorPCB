// Converte a biblioteca 3D do KiCad (STEP) para o formato leve. Pode parar e continuar.
// Uso: NODE_PATH=PASTA/node_modules node tools/converter_pecas.mjs PASTA_3DMODELS PASTA_SAIDA PARTE DE
import fs from 'node:fs'; import path from 'node:path'; import { createRequire } from 'node:module';
import { paraBin } from '../analisador/web/fonte/malha.js';
const [, , E, S, k, n] = process.argv, occt = createRequire(process.env.NODE_PATH + '/x.js')('occt-import-js'); let O = await occt();
const L = fs.readdirSync(E).filter((d) => d.endsWith('.3dshapes')).sort().flatMap((d) => fs.readdirSync(path.join(E, d)).filter((f) => /\.(step|stp)$/i.test(f)).map((f) => [d, f]));
const op = (d, a) => ({ linearUnit: 'millimeter', linearDeflectionType: 'absolute_value', linearDeflection: d, angularDeflection: a });
let feitos = 0;
for (let i = +k; i < L.length; i += +n) {
  const [d, f] = L[i], de = path.join(E, d, f), para = path.join(S, d.replace('.3dshapes', ''), f.replace(/\.(step|stp)$/i, '.bin')); if (fs.existsSync(para) || fs.existsSync(para + '.erro')) continue;
  fs.mkdirSync(path.dirname(para), { recursive: true }); fs.writeFileSync(para + '.erro', 'interrompido');
  try {
    const b = fs.readFileSync(fs.realpathSync(de)); let r = O.ReadStepFile(b, op(0.06, 0.6)); if (!r.success) throw new Error('não leu');
    if (r.meshes.reduce((a, m) => a + m.index.array.length / 3, 0) > 40000) r = O.ReadStepFile(b, op(0.2, 1.2));
    fs.writeFileSync(para, paraBin(r.meshes)); fs.unlinkSync(para + '.erro');
  } catch (e) { fs.writeFileSync(para + '.erro', String(e.message || e)); O = await occt(); }
  if (++feitos % 150 === 0) O = await occt();     // a memória do leitor só cresce: recomeça de tempos em tempos
}
