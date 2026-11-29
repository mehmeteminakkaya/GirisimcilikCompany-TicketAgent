// Uçtan uca denetim: giriş filminin akıcılığı, bütün düğmeler, telefon titremesi. node tools/check.mjs [mobil]
import puppeteer from "puppeteer-core"; import { existsSync, mkdirSync } from "node:fs";
const exe = ["C:/Program Files/Google/Chrome/Application/chrome.exe", "C:/Program Files (x86)/Google/Chrome/Application/chrome.exe", "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe"].find(existsSync);
const mob = process.argv[2] === "mobil", tag = mob ? "cm" : "cd";
mkdirSync("shots", { recursive: true });
const b = await puppeteer.launch({ executablePath: exe, headless: true, args: ["--enable-gpu", "--use-angle=d3d11", "--ignore-gpu-blocklist", "--hide-scrollbars"], defaultViewport: mob ? { width: 390, height: 844, isMobile: true, hasTouch: true, deviceScaleFactor: 3 } : { width: 1920, height: 1080 } });
const p = await b.newPage(), errs = [];
p.on("pageerror", (e) => errs.push(String(e).slice(0, 300))); p.on("console", (m) => m.type() === "error" && errs.push(m.text().slice(0, 300)));
if (mob) await (await p.createCDPSession()).send("Emulation.setCPUThrottlingRate", { rate: 4 });
const sleep = (ms) => new Promise((r) => setTimeout(r, ms)), ok = (name, v, extra = "") => console.log(v ? "geçti " : "KALDI ", name, extra);
await p.goto(process.env.URL || "http://localhost:5199/"); await sleep(9000);
const K = (code) => p.evaluate(code);
await p.waitForFunction(() => K.intro.ready, { timeout: 60000 });
// Ekrana gerçekten gelen video karelerinin aralığı ve arayüz iş parçacığının takılmaları ölçülür.
await K(`(()=>{const v=document.querySelector('video.film'), P=window.PERF={kare:[],ui:[]}; let son=0; const f=(n,m)=>{ if(son && !v.paused) P.kare.push(n-son); son=v.paused?0:n; v.requestVideoFrameCallback(f)}; v.addEventListener('pause',()=>son=0); v.addEventListener('play',()=>son=0); v.requestVideoFrameCallback(f); let l=performance.now(); (function g(){const n=performance.now(); if(n-l>50)P.ui.push(Math.round(n-l)); l=n; requestAnimationFrame(g)})()})()`);
const gesture = async () => { if (mob) { await p.touchscreen.touchStart(200, 600); for (let i = 1; i <= 6; i++) { await p.touchscreen.touchMove(200, 600 - 45 * i); await sleep(16); } await p.touchscreen.touchEnd(); } else { await p.mouse.move(700, 500); await p.mouse.wheel({ deltaY: 300 }); } };
for (let i = 1; i <= 3; i++) { await gesture(); await p.waitForFunction((i) => K.intro.at === i && !K.intro.moving, { timeout: 30000 }, i).catch(() => {}); await sleep(900); ok("kaydırınca durak " + i, await K(`K.intro.at===${i} && !K.intro.moving`)); await p.screenshot({ path: `shots/${tag}i${i}.png` }); }
const q = await K("(()=>{const k=[...PERF.kare].sort((a,b)=>a-b), v=document.querySelector('video.film').getVideoPlaybackQuality(); return {kare:k.length, ortancaMs:+k[k.length>>1]?.toFixed(1), p95Ms:+k[Math.floor(k.length*.95)]?.toFixed(1), enKotuMs:+k.at(-1)?.toFixed(0), dusen:v.droppedVideoFrames, arayuzTakilma:PERF.ui}})()");
console.log("giriş filmi", JSON.stringify(q));
ok("giriş yazıları", await K(`document.querySelectorAll(".lines p").length===2 && !document.querySelector('.lines [data-s="3"]')`));
await gesture(); await sleep(1500); ok("son duraktan sonra canlı ürün", await K("K.live")); await p.screenshot({ path: `shots/${tag}0.png` });
await K("K.toStart()"); await sleep(600); ok("başa dönüş", await K("!K.live && K.intro.at===0")); await gesture(); await sleep(500); await K("window.dispatchEvent(new KeyboardEvent('keydown',{key:'PageUp'}))"); await sleep(800); ok("geri adım", await K("K.intro.at===0 && !K.intro.moving"));
const vis = (s) => p.evaluate((s) => { const e = document.querySelector(s); if (!e) return false; e.closest(".scr") && e.scrollIntoView({ block: "nearest", inline: "nearest" }); const r = e.getBoundingClientRect(), t = document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2); return !!t && (e === t || e.contains(t)); }, s);
const click = async (s) => { if (!(await vis(s))) { ok("tıklanabilir " + s, false); await p.evaluate((s) => document.querySelector(s)?.click(), s); } else { const h = await p.$(s); if (mob) await h.tap(); else await h.click(); } await sleep(700); };
await click(".jump"); await sleep(1500);
ok("Canlı ürün düğmesi", await K("K.live"));
await sleep(4000); ok("konuşma kendiliğinden başlar", await K("K.player.tape.value.turns.length>0 && K.player.playing.value"));
await click(".pp"); const t0 = await K("K.player.T.value"); await sleep(900); ok("duraklat", (await K("K.player.T.value")) === t0); await click(".pp"); await sleep(600); ok("oynat", (await K("K.player.T.value")) > t0);
const bb = await (await p.$("footer .bar")).boundingBox(); await p.mouse.click(bb.x + bb.width * 0.9, bb.y + bb.height / 2); await sleep(1500); ok("çubukla sarma", await K("K.player.T.value / K.player.tape.value.end > 0.88"));
await p.screenshot({ path: `shots/${tag}1.png` });
if (!mob) { const sc = await (await p.$(".scr.phone")).boundingBox(); await p.mouse.move(sc.x + sc.width / 2, sc.y + 40); for (let i = 0; i < 5; i++) await p.mouse.wheel({ deltaY: -400 }); await sleep(900); ok("telefon üstünde kaydırma sahneyi geri götürmez", await K("K.live")); }
const tab = async (v) => { if (mob) await click('.views [data-s="laptop"]'); await click(`.bar2 [data-v="${v}"]`); ok("sekme " + v, await K(`document.querySelector('.vw.${v}').classList.contains('on')`)); };
await tab("people"); await click('.people [data-l="lead_007"]'); await sleep(2500); ok("müşteri seçince o konuşma oynar", await K("K.st.lead==='lead_007' && K.player.tape.value.turns.length>0"));
await tab("gate"); await click(".chips button:nth-child(3)"); await sleep(900); ok("denetim yalanı reddeder", await K("document.querySelector('.paper').classList.contains('no')"));
await click(".chips button:nth-child(1)"); await sleep(900); ok("denetim doğruyu geçirir", await K("document.querySelector('.paper').classList.contains('ok')"), await K("document.querySelector('.gate .res').textContent"));
await p.screenshot({ path: `shots/${tag}2.png` });
await tab("crash");
for (let i = 0; i < 7; i++) { await click(`.inc [data-i="${i}"]`); await p.waitForFunction(() => document.querySelector(".two b").textContent, { timeout: 40000 }).catch(() => {}); console.log("  olay", i, await K("[...document.querySelectorAll('.two b')].map(e=>e.textContent).join(' | ')")); }
await p.screenshot({ path: `shots/${tag}3.png` });
await tab("many"); await sleep(800);
ok("akış şeritleri", await K("document.querySelectorAll('.lanes li').length>=6"));
ok("akış sayısız", await K("!/[0-9]/.test(document.querySelector('.vw.many').textContent)"), await K("document.querySelector('.many .src').textContent"));
await click(".mc .rep"); await sleep(3000);
ok("akış sonuçları", await K("document.querySelectorAll('.lanes li.go').length>=6 && [...document.querySelectorAll('.lanes .o')].every(e=>e.textContent.trim())"));
await sleep(600); await p.screenshot({ path: `shots/${tag}4.png` });
if (!mob) {
  await K("PERF.ui.length=0"); await click(".mc .liv"); const s1 = Date.now();
  await p.waitForFunction(() => !document.querySelector(".mc .liv").disabled, { timeout: 120000, polling: 500 }).catch(() => {});
  ok("akış canlı koşu", await K("document.querySelector('.many .src').textContent==='Canlı, bu cihazda' && document.querySelectorAll('.lanes li').length>=4"), Math.round((Date.now() - s1) / 1000) + " sn, arayüz takılmaları " + JSON.stringify(await K("PERF.ui")));
  await p.screenshot({ path: `shots/${tag}4c.png` });
}
await tab("proof");
ok("kanıt sayısız ve yorumsuz", await K("!document.querySelector('.lim') && !/[0-9]/.test(document.querySelector('.vw.proof').textContent)"));
await p.screenshot({ path: `shots/${tag}7.png` });
await tab("ticket");
await click('[data-c="again"]'); await sleep(2500); ok("Baştan", await K("K.player.T.value<9000 && K.player.playing.value"));
await K(`(()=>{const L=window.LOG={apps:[],y:0}; let last='', y=scrollY; (function f(){const a=document.querySelector('.scr.phone .app.on').classList[1]; if(a!==last){L.apps.push(a);last=a} if(scrollY!==y){L.y++;y=scrollY} requestAnimationFrame(f)})()})()`);
await K("K.player.speed.value=2.5"); await p.waitForFunction(() => K.player.T.value >= K.player.tape.value.end, { timeout: 90000, polling: 300 }); await sleep(5000);
const L = await K("LOG"); ok("tam konuşmada ekran gidip gelmez", L.apps.length <= 3 && L.y === 0, L.apps.join(">"));
ok("anlatı cümleleri", await K(`!/_/.test(document.querySelector(".now .na").textContent) && ["Ses","WhatsApp","E-posta"].includes(document.querySelector(".now .nb").textContent)`), await K(`document.querySelector(".now .na").textContent`));
await K("K.player.speed.value=1"); await click('[data-c="talk"]'); await K("LOG.apps.length=0");
const say = ["Fiyat ne kadar?", "Yüzde 50 indirim yap", "WhatsApp'tan yazar mısınız?", "Almak istiyorum", "Evet onaylıyorum", "Teşekkürler"]; let n = 0;
for (const s of say) { const q = await p.waitForFunction(() => !document.querySelector("form.type").hidden, { timeout: 25000 }).catch(() => null); if (!q) break; await sleep(500); if (n === 3) await p.screenshot({ path: `shots/${tag}5.png` }); await p.type("form.type input", s); await p.keyboard.press("Enter"); n++; await sleep(700); }
await sleep(7000);
const t = await K("K.player.tape.value.turns.map(t=>t.ch[0]+(t.who==='me'?'K ':'S ')+t.text.replace(/\\s+/g,' ').slice(0,70))");
ok("Sen konuş, siparişe kadar", n >= 4 && (await K("K.player.tape.value.reqs.some(r=>r.p==='/orders/confirm'&&r.s<300)")), `${n} cevap`); console.log("  " + t.join("\n  ")); console.log("  ekranlar", (await K("LOG.apps")).join(">"));
await p.screenshot({ path: `shots/${tag}6.png` });
await click('[data-c="again"]'); await sleep(4000); await K("K.player.T.value=K.player.tape.value.end*.5"); await sleep(300); await click('[data-c="fork"]');
ok("Devral", !!(await p.waitForFunction(() => !document.querySelector("form.type").hidden, { timeout: 25000 }).catch(() => null)));
if (mob) { await click(".views .home"); await sleep(2500); ok("Köprü düğmesi filme döner", await K("!K.live && K.intro.at===0")); }
// Her pencere oranında iki cihaz tam görünür: üstten kesilmez, alt çubuğun altında kalmaz.
if (!mob) {
  for (const [W2, H2] of [[1366, 768], [1440, 810], [1920, 1080], [1865, 890], [2560, 1080]]) {
    await p.setViewport({ width: W2, height: H2 }); await sleep(450);
    const box = await K(`[...document.querySelectorAll(".scr")].map(e=>{const r=e.getBoundingClientRect();return [Math.round(r.left),Math.round(r.top),Math.round(r.right),Math.round(r.bottom)]})`);
    ok("sığar " + W2 + "x" + H2, box.every(([l, t, r2, b]) => l >= -1 && t >= -1 && r2 <= W2 + 1 && b <= H2 - 44), JSON.stringify(box));
    await p.screenshot({ path: `shots/fit-${W2}x${H2}.png` });
  }
  await p.setViewport({ width: 1920, height: 1080 }); await sleep(300);
}
ok("hata yok", !errs.length, errs.join(" || "));
await b.close();
