// node tools/pic.mjs "<js>" ad [w h] : sayfada kod çalıştırıp görüntü alır
import puppeteer from "puppeteer-core"; import { existsSync, mkdirSync } from "node:fs";
const exe = ["C:/Program Files/Google/Chrome/Application/chrome.exe", "C:/Program Files (x86)/Google/Chrome/Application/chrome.exe", "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe"].find(existsSync);
mkdirSync("shots", { recursive: true });
const [, , W = "1440", H = "810", ...steps] = process.argv;
const b = await puppeteer.launch({ executablePath: exe, headless: true, args: ["--enable-gpu", "--use-angle=d3d11", "--ignore-gpu-blocklist", "--hide-scrollbars"], defaultViewport: { width: +W, height: +H, ...(+W < 900 ? { isMobile: true, hasTouch: true, deviceScaleFactor: 2 } : {}) } });
const p = await b.newPage();
p.on("console", (m) => ["error", "warn"].includes(m.type()) && console.log(m.type(), m.text().slice(0, 400))); p.on("pageerror", (e) => console.log("ERR", String(e.stack || e).slice(0, 600)));
await p.goto(process.env.URL || "http://localhost:5199/" + (process.env.HASH || ""));
await new Promise((r) => setTimeout(r, 2500));
for (const s of steps) { const [name, ms, code] = s.split("::"); if (code) { const r = await p.evaluate(`(async()=>{${code}})()`).catch((e) => "EVAL " + String(e).slice(0, 300)); if (r !== undefined) console.log(name, JSON.stringify(r)); } await new Promise((r) => setTimeout(r, +ms || 1000)); if (name && name[0] !== "_") await p.screenshot({ path: `shots/${name}.png` }); }
console.log("fps", await p.evaluate(() => new Promise((r) => { let n = 0; const a = performance.now(); requestAnimationFrame(function k() { if (++n < 60) requestAnimationFrame(k); else r(Math.round(60000 / (performance.now() - a))); }); })));
await b.close();
