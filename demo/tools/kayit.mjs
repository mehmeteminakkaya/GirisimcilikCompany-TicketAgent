// 1.000 sekmesinin kayıtlı koşusu: ajanı tohum 1453 ile gerçekten koşturur, sonucu src/kayit.json'a yazar.
// Ajan değişince yeniden çalıştır: npm run prep && node tools/kayit.mjs
import { loadPyodide } from "pyodide";
import { readFileSync, writeFileSync } from "node:fs";

const TOHUM = 1453, SAYI = 1000;
const py = await loadPyodide();
py.unpackArchive(new Uint8Array(readFileSync("public/py/site.zip")).buffer, "zip", { extractDir: "/app" });
py.runPython("import sys; sys.path.insert(0, '/app')");
const satis = new Array(SAYI), ihlal = new Array(SAYI);
const basla = Date.now();
await py.pyimport("harness").fleet(TOHUM, SAYI, 0, SAYI, 1, (s) => { const r = JSON.parse(s); satis[r.i] = r.sold ? "1" : "0"; ihlal[r.i] = r.bad.length ? 1 : 0; });
const kayit = { tohum: TOHUM, sayi: SAYI, satis: satis.join(""), ihlal: ihlal.flatMap((v, i) => (v ? [i] : [])), tarih: new Date().toISOString() };
writeFileSync("src/kayit.json", JSON.stringify(kayit));
console.log(SAYI, "konuşma,", [...kayit.satis].filter((c) => c === "1").length, "satış,", kayit.ihlal.length, "ihlalli,", Math.round((Date.now() - basla) / 1000), "sn");
