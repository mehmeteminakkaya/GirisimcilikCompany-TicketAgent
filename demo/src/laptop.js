// Dizüstü: ajanın tarafı. Her sekme bu ekranın içinde çalışan bir görünüm.
import { record, gate, ready, leads, fleet, warmFleet } from "./engine/agent.js";
import kayit from "./kayit.json";
import { money, nf, MOVE, KIND, OBJ, TIER, CH, WHY, FAULT } from "./engine/words.js";

const esc = (s) => String(s).replace(/[&<>]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;" })[c]);
const VIEWS = [["ticket", "Bilet"], ["people", "Müşteriler"], ["gate", "Denetim"], ["crash", "Dayanıklılık"], ["many", "1.000"], ["proof", "Kanıt"]];
const FOIL = [["#6aa8ff", 0], ["#b98bff", 0.25], ["#ff8cbb", 0.45], ["#ffc46e", 0.65], ["#7fe0a8", 0.85], ["#6fd0ff", 1]];
const TOPIC = { price: "fiyat", travel: "yol", program: "program", guarantee: "garanti", discount: "indirim", payment: "ödeme", combine: "kod birleştirme", refund: "iade" };
const LIES = ["Fiyat EARLY20 ile $231.20.", "Size özel $99.", "Görüşmeniz garanti.", "Uçak bilete dahil.", "Son 3 bilet kaldı!"];
const post = (path) => ({ crash: { method: "POST", path, nth: 1 } });
const INC = [["Yer ayırırken süreç ölür", post("/ticket-holds")], ["Mesaj giderken süreç ölür", post("/messages")], ["Sipariş anında süreç ölür", post("/orders/confirm")], ["Sipariş yanıtı kaybolur", { fault: "lost_confirm" }], ["Her olay üç kez gelir", { fault: "duplicate" }], ["Hız sınırı", { fault: "throttle" }], ["Onay anında fiyat değişir", { fault: "price" }]];
const PROOF = [["10/10", "Açık senaryo, gerçek sandbox, dört koşu (28–29 Kasım)", 25], ["16/16", "Zor cümle, Claude ile", 20], ["8", "Çökme noktası, hepsinde tek sipariş", 15], ["2,3 sn", "Model çağrısı, tur başına bir", 10], ["0", "İzinsiz temas", 10], ["15", "Kural, göndermeden önce", 8], ["2,1 sn", "21 müşteri, sırayla 22,7 sn", 7], ["718", "Çevrimdışı test", 5]];

export function createLaptop(el, player, api) {
  el.innerHTML = `<div class="bar2"><b>Köprü</b><nav>${VIEWS.map(([k, n]) => `<button data-v="${k}">${n}</button>`).join("")}</nav><span class="st"></span></div>
  <div class="vw ticket on"><div class="tk"><img class="base" alt="" src="film/flat-blank.webp"/><img class="ghost" alt="" src="film/flat-full.webp"/><img class="lay l-head" alt="" src="film/flat-full.webp"/><img class="lay l-strip" alt="" src="film/flat-full.webp"/><img class="lay l-word" alt="" src="film/flat-full.webp"/><img class="lay l-bar" alt="" src="film/flat-full.webp"/><div class="dyn"><span class="nm"></span><span class="ti"></span><b class="pr"></b></div></div>
    <div class="now"><p class="na"></p><svg viewBox="0 0 60 12"><path d="M1 6H58M53 1.5 58.5 6 53 10.5"/></svg><p class="nb"></p></div><canvas class="thr"></canvas></div>
  <div class="vw people"><ul></ul></div>
  <div class="vw gate"><div class="paper"><svg class="wm" viewBox="0 0 640 220"><path d="M10 168H630M140 30V206M500 30V206M10 168 140 30Q320 286 500 30L630 168"/><path d="${Array.from({ length: 35 }, (_, i) => { const x = 150 + i * 10, k = (x - 320) / 180; return `M${x} ${158 - 128 * k * k}V168`; }).join("")}"/></svg><div class="void" aria-hidden="true">${"<span>GEÇERSİZ</span>".repeat(48)}</div><textarea rows="2" maxlength="110" spellcheck="false" aria-label="Ajanın söyleyeceği cümle"></textarea></div><p class="res"></p><div class="chips">${LIES.map((l) => `<button>${l}</button>`).join("")}</div></div>
  <div class="vw crash"><div class="inc">${INC.map(([n], i) => `<button data-i="${i}">${n}</button>`).join("")}</div><div class="lanes2"><canvas></canvas><div class="two"><div><span>Korumasız</span><b></b></div><div><span>Köprü</span><b></b></div></div></div></div>
  <div class="vw many"><video muted playsinline preload="none" poster="video/yelpaze.jpg" src="video/yelpaze.mp4"></video><div class="mc"><div><p><span class="src">Kayıtlı koşu</span><button type="button" class="liv">Canlı koştur</button></p><form><input inputmode="numeric" maxlength="9" value="1453" aria-label="Bir sayı"/><button>Başlat</button></form></div><dl><div><dd>0</dd><dt>konuşma</dt></div><div><dd>0</dd><dt>bilet</dt></div><div><dd>0</dd><dt>ihlal</dt></div></dl></div></div>
  <div class="vw proof"><div class="g">${PROOF.map(([n, t, p]) => `<article><span>${p} puan</span><b>${n}</b><p>${t}</p></article>`).join("")}</div><p class="lim">Bağımsız hakem model 28 zor konuşmanın 9’unu geçirdi. Cümlelerin gövdesi şablon, gecikmeli takip yok, gizli senaryolar ölçülmedi, son iki itiraz düzeltmesi gerçek sandbox’ta koşmadı. Bu sayfadaki müşteriler ve sunucu yapay; ajan burada kural tabanlı anlayıcıyla çalışır.</p></div>`;
  const q = (s) => el.querySelector(s);
  let view = "ticket";
  function go(v) {
    view = v;
    el.querySelectorAll(".vw").forEach((n) => n.classList.toggle("on", n.classList.contains(v)));
    el.querySelectorAll(".bar2 button").forEach((b) => b.classList.toggle("on", b.dataset.v === v));
    if (v === "people") people(); if (v === "gate") { if (!ta.value) ta.value = LIES[1]; judge(); } if (v === "crash" && !ran) crash(0); 
  }
  q(".bar2 nav").onclick = (e) => { const b = e.target.closest("button"); if (b) go(b.dataset.v); };

  // ---------------------------------------------------------------- müşteriler
  function people() {
    q(".people ul").innerHTML = leads.value.map((l) => { const off = !l.perm.voice && !l.perm.whatsapp && !l.perm.email; return `<li><button data-l="${l.id}" class="${l.id === api.lead() ? "on" : ""}"><b>${esc(l.name)}</b><span>${off ? "iletişim istemiyor" : esc(l.city) + (l.perm.voice ? "" : ", aranmaz")}</span></button></li>`; }).join("");
  }
  q(".people ul").onclick = (e) => { const b = e.target.closest("button"); if (b) { go("ticket"); api.play(b.dataset.l); } };

  // ---------------------------------------------------------------- denetim
  const ta = q(".gate textarea"), paper = q(".paper"), res = q(".gate .res"); let jt = 0, jn = 0;
  async function judge() {
    const t = ta.value.trim(), my = ++jn;
    if (!t) { paper.className = "paper"; res.textContent = ""; return; }
    await ready; const r = await gate(t); if (my !== jn) return;
    const v = r.violations[0]; paper.className = "paper " + (v ? "no" : "ok"); res.textContent = v ? WHY[v.rule] || v.detail : "Kayıtla doğrulandı. Gönderilir.";
    el.querySelectorAll(".chips button").forEach((b) => b.classList.toggle("on", b.textContent === t));
  }
  ta.oninput = () => { clearTimeout(jt); jn++; jt = setTimeout(judge, 200); };
  ta.onkeydown = (e) => { if (e.key === "Enter") { e.preventDefault(); judge(); } };
  q(".chips").onclick = (e) => { const b = e.target.closest("button"); if (b) { ta.value = b.textContent; judge(); } };

  // ---------------------------------------------------------------- dayanıklılık
  const cc = q(".crash canvas"); let ran = null, ct = 0, c0 = 0, crashN = 0;
  async function crash(i) {
    const my = ++crashN; el.querySelectorAll(".inc button").forEach((b, k) => b.classList.toggle("on", k === i));
    const [A, B] = el.querySelectorAll(".two b"); A.textContent = B.textContent = ""; ran = null; await ready;
    const c = { lead: "lead_014", script: { language: "tr", objections: ["investor_guarantee"], buy_channel: "whatsapp" }, ...INC[i][1] };
    const runs = [];
    for (const naive of [true, false]) { const evs = await record({ ...c, naive, limit: naive ? 260 : 0 }); const pts = []; let seg = 0; for (const e of evs) { if (e.t === "req" && e.m !== "GET") pts.push({ seg, call: e.p === "/simulations/start" && e.s < 300, order: e.p === "/orders/confirm" && e.s > 0 && e.s < 300 && !e.replayed, bad: e.s >= 400 || e.lost, rep: e.replayed }); else if (e.t === "crash" || e.t === "inject") pts.push({ seg, crash: true }); else if (e.t === "restart") seg++; } runs.push({ pts, done: evs.findLast((e) => e.t === "done") }); }
    if (my !== crashN) return; ran = runs; c0 = performance.now(); ct = 0;
  }
  q(".inc").onclick = (e) => { const b = e.target.closest("button"); if (b) crash(+b.dataset.i); };
  function drawCrash(now) {
    const d = Math.min(2, devicePixelRatio), w = cc.clientWidth, h = cc.clientHeight; if (!w || !ran) return; if (cc.width !== Math.round(w * d)) { cc.width = Math.round(w * d); cc.height = Math.round(h * d); }
    const g = cc.getContext("2d"), u = w / 100; g.setTransform(d, 0, 0, d, 0, 0); g.clearRect(0, 0, w, h); const n = (now - c0) / 80; let fin = true;
    const gr = g.createLinearGradient(0, 0, w * 0.75, 0); FOIL.forEach(([c, s]) => gr.addColorStop(s, c));
    ran.forEach((r, i) => {
      const y0 = h * (i ? 0.64 : 0.12), dy = h * 0.13, step = (w * 0.94) / Math.max(24, Math.min(44, r.pts.length + 1)); let x = u * 2, px = x, py = y0, seg = 0; const dots = [];
      r.pts.slice(0, 44).forEach((p, k) => {
        if (k > n) { fin = false; return; }
        if (p.seg !== seg) { seg = p.seg; if (!i) { x = u * 2; px = x; py = y0 + dy; } }
        const y = y0 + (i ? 0 : seg * dy);
        if (p.crash) { const s = u * 1.2; g.strokeStyle = "#d8412a"; g.lineWidth = u * 0.4; g.lineCap = "round"; g.beginPath(); g.moveTo(x - s, y - s); g.lineTo(x + s, y + s); g.moveTo(x + s, y - s); g.lineTo(x - s, y + s); g.stroke(); x += step; px = x; return; }
        g.strokeStyle = i ? gr : "#1c1b1955"; g.lineWidth = i ? u * 0.55 : u * 0.28; g.lineCap = "round"; g.beginPath(); g.moveTo(px, py); g.lineTo(x, y); g.stroke();
        const dx = x; dots.push(() => { const x = dx; if (p.call || p.order) { g.beginPath(); g.arc(x, y, u * (p.order ? 1.5 : 1), 0, 7); g.fillStyle = p.order ? gr : "#1c1b19"; g.fill(); g.font = `500 ${Math.max(11, u * 2.3)}px "Host Grotesk Variable"`; g.fillStyle = "#1c1b19"; g.fillText(p.order ? "bilet" : "arama", x - u * 1.6, y - u * 2.6); }
        else { g.beginPath(); g.arc(x, y, u * 0.42, 0, 7); g.fillStyle = p.bad ? "#d8412a" : p.rep ? "#0d8f63" : "#1c1b19"; g.fill(); } });
        px = x; py = y; x += step;
      });
      dots.forEach((f) => f());
    });
    if (fin) { const [A, B] = el.querySelectorAll(".two b"); if (!A.textContent) ran.forEach((r, i) => ([A, B][i].textContent = `${r.done.sims} arama, ${r.done.orders.length} bilet`)); }
  }

  // ---------------------------------------------------------------- 1.000
  // Varsayılan tohum kayıtlı koşudan oynar (telefon da bilgisayar da yorulmaz); başka tohum ya da "Canlı koştur" ajanı burada çalıştırır.
  const fan = q(".many video"), mf = q(".many form"), mb = q(".many form button"), lb = q(".many .liv"), mi = q(".many input"), nums = el.querySelectorAll(".many dd"), src = q(".many .src");
  let pouring = false;
  const seedOf = () => parseInt(mi.value.replace(/\D/g, "") || "1", 10);
  const label = () => (src.textContent = seedOf() === kayit.tohum ? "Kayıtlı koşu" : "Canlı koşar");
  mi.oninput = label;
  async function pour(isLive) {
    if (pouring) return; pouring = true; mb.disabled = lb.disabled = true;
    const seed = seedOf(); mi.value = seed; nums.forEach((n) => (n.textContent = "0"));
    fan.currentTime = 0; fan.play().catch(() => {});
    const rows = []; let shown = 0, sold = 0, bad = 0, done = false;
    const iv = setInterval(() => {
      const left = rows.length - shown; if (left > 0) { const n = Math.max(1, Math.ceil(left * (isLive ? 0.25 : 0.06))); for (const r of rows.slice(shown, shown + n)) { sold += r.sold; bad += r.bad; } shown += Math.min(n, left); nums[0].textContent = nf(shown); nums[1].textContent = nf(sold); nums[2].textContent = bad; }
      else if (done) { clearInterval(iv); pouring = false; mb.disabled = lb.disabled = false; mb.textContent = "Yeniden"; }
    }, 80);
    try {
      if (!isLive) { src.textContent = "Kayıtlı koşu"; const lies = new Set(kayit.ihlal); for (let i = 0; i < kayit.sayi; i++) rows.push({ sold: kayit.satis[i] === "1" ? 1 : 0, bad: lies.has(i) ? 1 : 0 }); mb.textContent = "Oynuyor"; }
      else {
        src.textContent = "Canlı koşu, bu cihazda"; mb.textContent = "Hazırlanıyor"; await Promise.all(warmFleet().map((w) => w.boot)); mb.textContent = "Konuşuyor";
        await fleet(seed, 1000, (rs) => { for (const r of rs) rows.push({ sold: r.sold ? 1 : 0, bad: r.bad.length ? 1 : 0 }); });
      }
    } catch { src.textContent = "Koşu başlatılamadı"; }
    done = true;
  }
  mf.onsubmit = (e) => { e.preventDefault(); pour(seedOf() !== kayit.tohum); };
  lb.onclick = () => pour(true);

  // ---------------------------------------------------------------- bilet
  q(".thr").onclick = (e) => { const r = e.currentTarget.getBoundingClientRect(), y = (e.clientY - r.top) / r.height; api.pin(y < 0.34 ? "voice" : y < 0.67 ? "whatsapp" : "email"); };
  let drawn = "", drawnTape = null;
  const cv = q(".thr"), tk = q(".tk"); let nk = "", key = "";
  function drawTicket(lead) {
    const T = player.T.value, tp = player.tape.value, ctx = player.ctx.value, vis = tp.turns.filter((t) => t.at <= T), orq = tp.reqs.find((r) => r.p === "/orders/confirm" && r.s >= 200 && r.s < 300 && r.at <= T);
    const k = [vis.length > 0, !!ctx?.quote, !!ctx?.hold || !!orq, !!orq, lead?.id, ctx?.tier_id].join();
    if (k !== key) { key = k; tk.classList.toggle("s1", vis.length > 0); tk.classList.toggle("s2", !!ctx?.quote); tk.classList.toggle("s3", !!(ctx?.hold || orq)); tk.classList.toggle("s4", !!orq); q(".nm").textContent = vis.length ? lead?.name || "" : ""; q(".ti").textContent = ctx?.quote ? TIER[ctx.tier_id] || "" : ""; q(".pr").textContent = ctx?.quote ? money(ctx.quote.final_price_usd) : ""; }
    const me = vis.findLast((t) => t.who === "me"), th = vis.findLast((t) => t.who === "them"); let a = "", b = "";
    if (th && (!me || th.id > me.id)) { const u = th.u; a = `“${th.text.slice(0, 66)}${th.text.length > 66 ? "…" : ""}”`; b = u ? [...new Set([...(u.questions || []).map((x) => TOPIC[x] || x), ...(u.objections || []).map((o) => OBJ[o] || o)])].slice(0, 2).join(", ") || (u.opt_out ? "iletişimi kes" : u.purchase && u.purchase !== "none" ? "satın alma" : "") : ""; }
    else if (me) { const c = me.cards?.find((x) => x.kind === "quote" || x.kind === "order") || me.cards?.[0]; a = [...new Set(me.moves)].slice(0, 2).map((m) => MOVE[m] || m).join(", ") || "yazılı özet"; b = c ? (c.kind === "lead" ? "müşteri kaydı" : `${KIND[c.kind] || c.kind} ${c.ref}`) : ""; }
    if (a + "|" + b !== nk) { nk = a + "|" + b; const n = q(".now"); n.classList.remove("in"); void n.offsetWidth; n.classList.add("in"); n.classList.toggle("solo", !b); q(".na").textContent = a; q(".nb").textContent = b; }
    const d = Math.min(2, devicePixelRatio), w = cv.clientWidth, h = cv.clientHeight; if (!w) return;
    const sig = [Math.round(T / 120), tp.turns.length, vis.length, w, h, key].join(); if (sig === drawn && drawnTape === tp) return; drawn = sig; drawnTape = tp;
    if (cv.width !== Math.round(w * d)) { cv.width = Math.round(w * d); cv.height = Math.round(h * d); }
    const g = cv.getContext("2d"); g.setTransform(d, 0, 0, d, 0, 0); g.clearRect(0, 0, w, h);
    const X = (t) => w * 0.11 + (t / Math.max(1, tp.end)) * w * 0.86, Y = { voice: h * 0.18, whatsapp: h * 0.5, email: h * 0.82 }, fs = Math.max(10, w * 0.0155);
    g.font = `450 ${fs}px "Host Grotesk Variable"`; g.fillStyle = "#1c1b19a0"; for (const c in Y) g.fillText(CH[c], 0, Y[c] + fs * 0.34);
    const gr = g.createLinearGradient(w * 0.1, 0, w * 0.97, 0); FOIL.forEach(([c, s]) => gr.addColorStop(s, c)); let px, py;
    for (const t of tp.turns) { const x = X(t.at), y = Y[t.ch]; if (px !== undefined) { const past = t.at <= T; g.strokeStyle = past ? gr : "#1c1b1916"; g.lineWidth = past ? Math.max(2, w * 0.0032) : 1; g.beginPath(); g.moveTo(px, py); g.bezierCurveTo((px + x) / 2, py, (px + x) / 2, y, x, y); g.stroke(); } px = x; py = y; }
    for (const t of vis) { g.beginPath(); g.arc(X(t.at), Y[t.ch], Math.max(2, w * (t.who === "me" ? 0.0052 : 0.0036)), 0, 7); g.fillStyle = t.who === "me" ? "#1c1b19" : "#fff"; g.fill(); g.lineWidth = 1.4; g.strokeStyle = "#1c1b19"; g.stroke(); }
  }
  go("ticket");
  return { go, get view() { return view; }, frame(lead, now, status) { if (view === "ticket") drawTicket(lead); else if (view === "crash") drawCrash(now); const s = q(".st"); if (s.textContent !== status) s.textContent = status; } };
}
