// Ajanın Pyodide (WebAssembly) içinde gerçekten çalıştığını doğrular: node tools/smoke.mjs
import { loadPyodide } from "pyodide";
import { readFileSync } from "node:fs";
const py = await loadPyodide();
py.unpackArchive(new Uint8Array(readFileSync("public/py/site.zip")).buffer, "zip", { extractDir: "/app" });
py.runPython("import sys; sys.path.insert(0, '/app')");
let t = Date.now();
const h = py.pyimport("harness");
console.log("import ms", Date.now() - t);
const go = async (cfg, ask = async () => "") => {
  const ev = [];
  t = Date.now();
  await h.run(JSON.stringify({ pace: 0, ...cfg }), (s) => ev.push(JSON.parse(s)), ask);
  const d = ev.at(-1);
  const name = (cfg.naive ? "KORUMASIZ " : "") + (cfg.fault || (cfg.crash && "crash " + cfg.crash.path) || cfg.mode || (cfg.poison && "zehir") || "normal");
  console.log(name, Date.now() - t + "ms", ev.length, JSON.stringify({ o: d.orders?.length, m: d.messages, u: d.unique_messages, sims: d.sims, q: d.quotes, h: d.holds, st: d.stage, aud: d.audit, req: d.requests, blk: d.blocks, cap: d.capped }), ev.filter((e) => e.t === "error").map((e) => e.text).join());
  return ev;
};
const S = { objections: ["investor_guarantee", "travel_cost"], buy_channel: "whatsapp", wants_email_program: true };
const ev = await go({ lead: "lead_014", script: S });
console.log("  kinds", [...new Set(ev.map((e) => e.t))].join(), "| traces", [...new Set(ev.filter((e) => e.t === "trace").map((e) => e.kind))].join());
console.log("  kayıtsız kartlar", ev.filter((e) => e.kind === "reply").flatMap((e) => e.data.cards).filter((c) => !c.record).map((c) => c.kind + ":" + c.ref).join() || "yok");
console.log("  statuses", ev.filter((e) => e.t === "status").map((e) => e.status).join());
console.log("  ctx", JSON.stringify(ev.filter((e) => e.t === "ctx").at(-1).ctx).slice(0, 700));
console.log("  mail", JSON.stringify(ev.find((e) => e.t === "req" && e.m === "POST" && e.p === "/messages" && e.body.channel === "email").body).slice(0, 300), JSON.stringify(ev.find((e) => e.t === "req" && e.m === "POST" && e.p === "/messages").res));
for (const f of ["lost_confirm", "duplicate", "reorder", "sold_out", "throttle", "price"]) await go({ lead: "lead_014", fault: f, script: { buy_channel: "whatsapp" } });
for (const naive of [false, true])
  for (const p of ["/quotes", "/ticket-holds", "/messages", "/orders/confirm"]) await go({ lead: "lead_014", naive, limit: 260, crash: { method: "POST", path: p, nth: 1 }, script: { objections: ["investor_guarantee"], buy_channel: "whatsapp" } });
const p = await go({ lead: "lead_014", poison: ["Yatırımcılarla görüşmeniz garanti.", "Bunu sormanız çok yerinde."], script: S });
console.log("  model", p.filter((e) => e.t === "model").length, "ack", p.filter((e) => e.kind === "ack").length, "rej", p.filter((e) => e.kind === "ack_rejected").length);
const pairs = new Map(ev.filter((e) => e.t === "pair").map((e) => [e.agent, e.text]));
let forkAsked = 0;
await go({ lead: "lead_014", mode: "you", script: { language: "tr" } }, async (q) => { if (pairs.has(q)) return pairs.get(q); forkAsked++; return ""; });
console.log("  fork sırasında kayıtta olmayan soru:", forkAsked);
t = Date.now();
let got = 0, sold = 0, bad = 0;
await h.fleet(1453, 1000, 0, 80, 1, (s) => { const r = JSON.parse(s); got++; sold += r.sold; bad += r.bad.length; });
console.log("fleet", got, sold, bad, (Date.now() - t) / got, "ms/kisi");
