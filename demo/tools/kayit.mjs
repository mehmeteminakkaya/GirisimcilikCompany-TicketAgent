// Akış sekmesinin kayıtlı koşusu: ajanı tohumla sahte sandbox'a karşı GERÇEKTEN koşturur, sonuçlardan
// örnek müşteri şeritlerini src/kayit.json'a yazar. Ekranda "Kayıtlı koşudan" olarak görünür.
// Ajan değişince yeniden çalıştır: npm run prep && node tools/kayit.mjs
import { loadPyodide } from "pyodide";
import { readFileSync, writeFileSync } from "node:fs";

const TOHUM = 1453, SAYI = 120, ORNEK = 8;
const py = await loadPyodide();
py.unpackArchive(new Uint8Array(readFileSync("public/py/site.zip")).buffer, "zip", { extractDir: "/app" });
py.runPython("import sys; sys.path.insert(0, '/app')");
const adlar = new Map(JSON.parse(py.pyimport("harness").leads()).map((l) => [l.id, l]));
const sonucOf = (r) => (r.sold ? "satis" : r.expect === "no_contact" || r.kind === "opt-out kayıtlı" ? "temas_yok" : ["ilgisiz", "kararsız, almaz", "opt-out"].includes(r.kind) ? "vazgecti" : "takip");
const rows = [];
const basla = Date.now();
await py.pyimport("harness").fleet(TOHUM, SAYI, 0, SAYI, 1, (s) => {
  const r = JSON.parse(s);
  rows.push({ ad: adlar.get(r.lead)?.name || r.lead, sehir: r.city, segment: r.segment, tur: r.kind, kanal: r.channel, sonuc: sonucOf(r) });
});
// Dört sonucun da göründüğü, müşteri tipleri çeşitli bir örnek: turlar dönüşümlü seçilir,
// aynı kişi ya da aynı müşteri tipi iki kez düşmez.
const grup = { satis: [], takip: [], vazgecti: [], temas_yok: [] };
for (const r of rows) grup[r.sonuc].push(r);
grup.temas_yok.sort((a, b) => (b.tur === "opt-out kayıtlı") - (a.tur === "opt-out kayıtlı"));
grup.vazgecti.sort((a, b) => (b.tur === "kararsız, almaz" || b.tur === "ilgisiz") - (a.tur === "kararsız, almaz" || a.tur === "ilgisiz"));
const kisiler = [], kullanim = new Set(), turlar = new Set();
for (let i = 0; kisiler.length < ORNEK; i++) {
  let eklendi = false;
  for (const k of Object.keys(grup)) {
    const r = grup[k].find((x) => !kullanim.has(x.ad) && !turlar.has(x.tur));
    if (r && kisiler.length < ORNEK) { kullanim.add(r.ad); turlar.add(r.tur); kisiler.push(r); eklendi = true; }
  }
  if (!eklendi) break;
}
const kayit = { tohum: TOHUM, sayi: SAYI, tarih: new Date().toISOString(), kisiler };
writeFileSync("src/kayit.json", JSON.stringify(kayit));
console.log(SAYI, "konuşma,", kisiler.length, "şerit,", Object.entries(grup).map(([k, v]) => k + "=" + v.length).join(" "), ",", Math.round((Date.now() - basla) / 1000), "sn");
