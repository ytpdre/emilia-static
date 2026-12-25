import { createRequire } from 'node:module';
import { readFileSync, existsSync } from 'node:fs';
import { join } from 'node:path';

const require = createRequire(import.meta.url);
const fflate = require('fflate');
const untarPack = require('../pages/untar.js');

const site = process.argv[2] || 'site';
const gp = [join(site, 'groups.json'), 'groups.json', join(site, 'packs', 'groups.json')].find(existsSync);
if (!gp) { console.error('[fflate] no groups.json'); process.exit(1); }
const g = JSON.parse(readFileSync(gp, 'utf8'));

let fail = 0, totEntries = 0, totGlb = 0, totDecl = 0;
const special = {};

for (const p of g.packs) {
  const buf = new Uint8Array(readFileSync(join(site, p.file)));
  const raw = fflate.gunzipSync(buf);

  let off = 0; const tf = {};
  while (off + 512 <= raw.length) {
    const h = raw.subarray(off, off + 512);
    let zero = true;
    for (let i = 0; i < 512; i++) { if (h[i] !== 0) { zero = false; break; } }
    if (zero) { off += 512; continue; }
    const t = h[156] ? String.fromCharCode(h[156]) : '0';
    let sizeStr = '';
    for (let i = 124; i < 136 && h[i] !== 0; i++) sizeStr += String.fromCharCode(h[i]);
    const size = parseInt(sizeStr.trim() || '0', 8) || 0;
    tf[t] = (tf[t] || 0) + 1;
    special[t] = (special[t] || 0) + 1;
    off += 512 + Math.ceil(size / 512) * 512;
  }

  const entries = untarPack(raw);
  const names = Object.keys(entries);
  const glbs = names.filter(n => n.toLowerCase().endsWith('.glb'));
  let bad = 0;
  for (const n of glbs) {
    const d = entries[n];
    if (!(d.length >= 4 && d[0] === 0x67 && d[1] === 0x6c && d[2] === 0x54 && d[3] === 0x46)) bad++;
  }
  const declared = p.items.map(i => i.path);
  const set = new Set(names);
  const missing = declared.filter(d => !set.has(d)).length;
  const extraGlb = glbs.filter(n => !declared.includes(n)).length;
  const ok = glbs.length === p.count && bad === 0 && missing === 0 && extraGlb === 0;
  totEntries += names.length; totGlb += glbs.length; totDecl += declared.length;
  console.log(`[fflate] ${p.id} ok=${ok} entries=${names.length} declared=${declared.length} glb=${glbs.length} badMagic=${bad} missing=${missing} extraGlb=${extraGlb} typeflags=${JSON.stringify(tf)}`);
  if (!ok) fail++;
}
console.log(`[fflate] packs=${g.packs.length} entries=${totEntries} glb=${totGlb} declaredTotal=${totDecl} typeflagSum=${JSON.stringify(special)}`);
if (fail) { console.error(`[fflate] FAIL packs=${fail}`); process.exit(1); }
console.log('[fflate] ALL OK');
