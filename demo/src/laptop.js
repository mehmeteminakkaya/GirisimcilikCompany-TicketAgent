// Dizüstü: ajanın tarafı. Her sekme bu ekranın içinde çalışan bir görünüm.
import { record, gate, ready, leads, fleet, warmFleet } from "./engine/agent.js";
import kayit from "./kayit.json";
import { money, SEG, TIER, CH, WHY } from "./engine/words.js";

const esc = (s) => String(s).replace(/[&<>]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;" })[c]);
const VIEWS = [["ticket", "Bilet"], ["people", "Müşteriler"], ["gate", "Denetim"], ["crash", "Dayanıklılık"], ["many", "Akış"], ["proof", "Kanıt"]];
const FOIL = [["#6aa8ff", 0], ["#b98bff", 0.25], ["#ff8cbb", 0.45], ["#ffc46e", 0.65], ["#7fe0a8", 0.85], ["#6fd0ff", 1]];
const LIES = ["Fiyat EARLY20 ile $231.20.", "Size özel $99.", "Görüşmeniz garanti.", "Uçak bilete dahil.", "Son 3 bilet kaldı!"];
const post = (path) => ({ crash: { method: "POST", path, nth: 1 } });
const INC = [["Yer ayırırken süreç ölür", post("/ticket-holds")], ["Mesaj giderken süreç ölür", post("/messages")], ["Sipariş anında süreç ölür", post("/orders/confirm")], ["Sipariş yanıtı kaybolur", { fault: "lost_confirm" }], ["Her olay üç kez gelir", { fault: "duplicate" }], ["Hız sınırı", { fault: "throttle" }], ["Onay anında fiyat değişir", { fault: "price" }]];
// Kanıt: sayı değil, çalışma biçimi. Her madde agent/src/kopru içindeki kuralın karşılığıdır.
const PROOF = [
  ["Tutar kayıttan gelir", "Fiyat hiçbir yerde hesaplanmaz; yalnızca sunucudaki teklif ya da liste kaydı okunur."],
  ["Mesaj gitmeden denetlenir", "Giden her cümle gönderilmeden kurallardan geçer; geçmezse olgu içermeyen güvenli yanıt gider."],
  ["Süreç ölse de tek sipariş", "Her yan etkinin adım türevi bir anahtarı vardır; yinelenen olay ikinci sipariş açmaz."],
  ["İzinsiz temas yok", "İzin verilmeyen kanala dokunulmaz; iletişim kaydı kapalıysa temas hiç denenmez."],
  ["Kişisel veri silinir", "Yazılan kart, telefon ve e-posta işlenmeden silinir; modele ve kayda ulaşmaz."],
  ["Onayın hakemi sunucudur", "Sipariş ancak sunucudaki açık onay kaydıyla açılır; kayıt yoksa yeniden sorulur."],
  ["Bilinmeyen uydurulmaz", "Kayıtta olmayan bilgi söylenmez; kayıtlarda yoksa ekibe iletilmek üzere not alınır."],
  ["Model tek cümle söyler", "Modelin yazdığı tek serbest cümle de denetimden geçer; sayı, kod ve söz içeremez."],
];

export function createLaptop(el, player, api) {
  el.innerHTML = `<div class="bar2"><b>Köprü</b><nav>${VIEWS.map(([k, n]) => `<button data-v="${k}">${n}</button>`).join("")}</nav><span class="st"></span></div>
  <div class="vw ticket on"><div class="tk"><img class="base" alt="" src="film/flat-blank.webp"/><img class="ghost" alt="" src="film/flat-full.webp"/><img class="lay l-head" alt="" src="film/flat-full.webp"/><img class="lay l-strip" alt="" src="film/flat-full.webp"/><img class="lay l-word" alt="" src="film/flat-full.webp"/><img class="lay l-bar" alt="" src="film/flat-full.webp"/><div class="dyn"><span class="nm"></span><span class="ti"></span><b class="pr"></b></div></div>
    <div class="now"><p class="na"></p><span class="nb"></span></div><canvas class="thr"></canvas></div>
  <div class="vw people"><ul></ul></div>
  <div class="vw gate"><div class="paper"><svg class="wm" viewBox="0 0 640 220"><path d="M10 168H630M140 30V206M500 30V206M10 168 140 30Q320 286 500 30L630 168"/><path d="${Array.from({ length: 35 }, (_, i) => { const x = 150 + i * 10, k = (x - 320) / 180; return `M${x} ${158 - 128 * k * k}V168`; }).join("")}"/></svg><div class="void" aria-hidden="true">${"<span>GEÇERSİZ</span>".repeat(48)}</div><textarea rows="2" maxlength="110" spellcheck="false" aria-label="Ajanın söyleyeceği cümle"></textarea></div><p class="res"></p><div class="chips">${LIES.map((l) => `<button>${l}</button>`).join("")}</div></div>
  <div class="vw crash"><div class="inc">${INC.map(([n], i) => `<button data-i="${i}">${n}</button>`).join("")}</div><div class="lanes2"><canvas></canvas><div class="two"><div><span>Korumasız</span><b></b></div><div><span>Köprü</span><b></b></div></div></div></div>
  <div class="vw many"><video muted playsinline preload="none" poster="video/yelpaze.jpg" src="video/yelpaze.mp4"></video><ul class="lanes"></ul><div class="mc"><p><span class="src">Kayıtlı koşudan</span><button type="button" class="liv">Canlı koştur</button></p><button type="button" class="rep">Yeniden</button></div></div>
  <div class="vw proof"><div class="g">${PROOF.map(([t, d]) => `<article><b>${t}</b><p>${d}</p></article>`).join("")}</div></div>`;
  const q = (s) => el.querySelector(s);
  let view = "ticket";
  function go(v) {
    view = v;
    el.querySelectorAll(".vw").forEach((n) => n.classList.toggle("on", n.classList.contains(v)));
    el.querySelectorAll(".bar2 button").forEach((b) => b.classList.toggle("on", b.dataset.v === v));
    if (v === "people") people(); if (v === "gate") { if (!ta.value) ta.value = LIES[1]; judge(); } if (v === "crash" && !ran) crash(0); if (v === "many" && !lanes.children.length) playRecorded();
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

  // ---------------------------------------------------------------- akış
  // Her şerit bir müşteri: hepsi aynı anda işlenir, sonuç şeridin ucunda belirir. Sayı yok, tek tek öyküler var.
  // Varsayılan olarak kayıtlı koşudan örnek oynar (ekranda yazar); "Canlı koştur" ajanı bu cihazda çalıştırır.
  const fan = q(".many video"), lb = q(".many .liv"), rep = q(".many .rep"), src = q(".many .src"), lanes = q(".many .lanes");
  const SONUC = { satis: "Bilet satıldı", takip: "Takibe alındı", vazgecti: "Vazgeçti", temas_yok: "Temas edilmedi" };
  const sonucOf = (r) => (r.sold ? "satis" : r.expect === "no_contact" || r.kind === "opt-out kayıtlı" ? "temas_yok" : ["ilgisiz", "kararsız, almaz", "opt-out"].includes(r.kind) ? "vazgecti" : "takip");
  const laneHTML = (r, i) => `<li style="--d:${(i * 0.16).toFixed(2)}s;--t:${(1 + (i % 3) * 0.22).toFixed(2)}s"><div><b>${esc(r.ad)}</b><span>${esc(SEG[r.segment] || r.segment)} · ${esc(r.tur)}</span></div><i><u></u></i><em class="o ${r.sonuc}">${SONUC[r.sonuc]}</em></li>`;
  let pouring = false;
  function playRecorded() {
    src.textContent = "Kayıtlı koşudan"; lb.disabled = rep.disabled = false;
    lanes.innerHTML = kayit.kisiler.map(laneHTML).join("");
    requestAnimationFrame(() => requestAnimationFrame(() => lanes.querySelectorAll("li").forEach((n) => n.classList.add("go"))));
  }
  async function pour() {
    if (pouring) return; pouring = true; lb.disabled = rep.disabled = true;
    src.textContent = "Canlı, bu cihazda"; lanes.replaceChildren();
    fan.currentTime = 0; fan.play().catch(() => {});
    try {
      await Promise.all(warmFleet().map((w) => w.boot));
      let i = 0;
      await fleet(Date.now() % 99991, 8, (rs) => {
        for (const r of rs) {
          lanes.insertAdjacentHTML("beforeend", laneHTML({ ad: leads.value.find((l) => l.id === r.lead)?.name || "Müşteri", segment: r.segment, tur: r.kind, sonuc: sonucOf(r) }, i++));
          const li = lanes.lastElementChild; requestAnimationFrame(() => li?.classList.add("go"));
        }
      });
    } catch { src.textContent = "Koşu başlatılamadı"; }
    pouring = false; lb.disabled = rep.disabled = false;
  }
  rep.onclick = playRecorded;
  lb.onclick = () => pour();

  // ---------------------------------------------------------------- bilet
  q(".thr").onclick = (e) => { const r = e.currentTarget.getBoundingClientRect(), y = (e.clientY - r.top) / r.height; api.pin(y < 0.34 ? "voice" : y < 0.67 ? "whatsapp" : "email"); };
  let drawn = "", drawnTape = null, nkT = 0;
  const cv = q(".thr"), tk = q(".tk"); let nk = "", key = "";
  // Anlatı: ham kayıt yerine o an ne olduğunu söyleyen tek cümle. Değişince zıplamaz, sönümlenerek değişir.
  const QS = { price: "fiyatı", travel: "yol ve konaklamayı", program: "programı", guarantee: "garantiyi", discount: "indirimi", payment: "ödemeyi", combine: "kod birleştirmeyi", refund: "iadeyi", visa: "vizeyi", speakers: "konuşmacıları", venue: "etkinlik yerini", dates: "tarihleri", matchmaking: "eşleştirmeyi", availability: "kalan yeri", who: "kimliğinizi", eligibility: "uygunluğu", includes: "biletin neleri kapsadığını", audience: "katılımcıları", invoice: "faturayı", cancel: "iptal etmeyi", contact: "ulaşım bilgisini" };
  const OB = { investor_guarantee: "Müşteri yatırımcı garantisi istedi.", travel_cost: "Müşteri yol masrafını merak etti.", online_value: "Müşteri online katılımı yeterli buldu.", price: "Müşteri fiyatı yüksek buldu.", think: "Müşteri düşünmek istedi.", consult: "Müşteri danışmak istedi.", schedule: "Müşteri tarihin kendine uymadığını söyledi." };
  const MV = { greet: "Köprü kendini tanıttı.", probe: "Köprü ihtiyacı sordu.", answer: "Köprü kayıttan yanıtladı.", price: "Köprü fiyatı sunucudaki tekliften söyledi.", recommend: "Köprü bilet önerdi.", offer_hold: "Köprü yer ayırmayı önerdi.", ask_confirm: "Köprü onayı sordu.", order_result: "Köprü sonucu bildirdi.", recap: "Köprü yazılı özet gönderdi.", email: "Köprü e-posta gönderdi.", no_guarantee: "Köprü garanti vermedi.", objection: "Köprü itirazı yanıtladı.", not_in_records: "Köprü kayıtlarda olmadığını söyledi.", channel_switch: "Köprü kanal değiştirdi.", close: "Köprü görüşmeyi kapattı.", handoff: "Köprü görüşmeyi insana devretti.", clarify: "Köprü soruyu netleştirdi.", ack: "Köprü karşıladı.", budget: "Köprü bütçeyle karşılaştırdı.", matchmaking: "Köprü eşleştirmeyi anlattı.", eligibility: "Köprü uygunluğu anlattı.", callback: "Köprü geri arama notu aldı.", problem: "Köprü sorunu ekibe bildirdi." };
  const MOVE_ORDER = ["order_result", "ask_confirm", "price", "offer_hold", "recommend", "recap", "email", "answer", "objection", "no_guarantee", "not_in_records", "probe", "budget", "matchmaking", "eligibility", "clarify", "callback", "problem", "greet", "channel_switch", "close", "handoff", "ack"];
  function narrate(t) {
    if (t.who === "them") {
      const u = t.u || {};
      if (u.opt_out) return "Müşteri iletişimi kesmek istedi.";
      if (u.purchase === "explicit_yes" || u.purchase === "intent") return "Müşteri bilet almak istedi.";
      if (u.purchase === "explicit_no") return "Müşteri almak istemedi.";
      if (u.not_interested) return "Müşteri ilgilenmedi.";
      if (u.handoff) return "Müşteri insan temsilci istedi.";
      if (u.busy) return "Müşteri müsait değildi.";
      const qs = [...new Set((u.questions || []).map((x) => QS[x]).filter(Boolean))].slice(0, 2);
      if (qs.length) return `Müşteri ${qs.join(" ve ")} sordu.`;
      const ob = (u.objections || []).map((o) => OB[o]).filter(Boolean);
      if (ob.length) return ob[0];
      if (u.thanks) return "Müşteri teşekkür etti.";
      return `“${t.text.slice(0, 66)}${t.text.length > 66 ? "…" : ""}”`;
    }
    const cards = t.cards || [];
    if (cards.some((c) => c.kind === "order")) return "Sipariş kayda geçti.";
    if (cards.some((c) => c.kind === "quote")) return "Köprü fiyatı sunucudaki tekliften söyledi.";
    if (cards.some((c) => c.kind === "hold")) return "Köprü yeri ayırdı.";
    const m = MOVE_ORDER.find((x) => (t.moves || []).includes(x));
    return MV[m] || (t.ch === "email" ? "Köprü e-posta gönderdi." : "Köprü yazdı.");
  }
  function drawTicket(lead) {
    const T = player.T.value, tp = player.tape.value, ctx = player.ctx.value, vis = tp.turns.filter((t) => t.at <= T), orq = tp.reqs.find((r) => r.p === "/orders/confirm" && r.s >= 200 && r.s < 300 && r.at <= T);
    const k = [vis.length > 0, !!ctx?.quote, !!ctx?.hold || !!orq, !!orq, lead?.id, ctx?.tier_id].join();
    if (k !== key) { key = k; tk.classList.toggle("s1", vis.length > 0); tk.classList.toggle("s2", !!ctx?.quote); tk.classList.toggle("s3", !!(ctx?.hold || orq)); tk.classList.toggle("s4", !!orq); q(".nm").textContent = vis.length ? lead?.name || "" : ""; q(".ti").textContent = ctx?.quote ? TIER[ctx.tier_id] || "" : ""; q(".pr").textContent = ctx?.quote ? money(ctx.quote.final_price_usd) : ""; }
    const cur = vis.at(-1), a = cur ? narrate(cur) : "", b = cur ? CH[cur.ch] || "" : "";
    if (a + "|" + b !== nk) {
      nk = a + "|" + b;
      const n = q(".now"); n.classList.add("out"); clearTimeout(nkT);
      nkT = setTimeout(() => { q(".na").textContent = a; q(".nb").textContent = b; q(".now").classList.remove("out"); }, 230);
    }
    const d = Math.min(2, devicePixelRatio), w = cv.clientWidth, h = cv.clientHeight; if (!w) return;
    const sig = [Math.round(T / 120), tp.turns.length, vis.length, w, h, key].join(); if (sig === drawn && drawnTape === tp) return; drawn = sig; drawnTape = tp;
    if (cv.width !== Math.round(w * d)) { cv.width = Math.round(w * d); cv.height = Math.round(h * d); }
    const g = cv.getContext("2d"); g.setTransform(d, 0, 0, d, 0, 0); g.clearRect(0, 0, w, h);
    const X = (t) => w * 0.11 + (t / Math.max(1, tp.end)) * w * 0.86, Y = { voice: h * 0.18, whatsapp: h * 0.5, email: h * 0.82 }, fs = Math.max(10, w * 0.0155);
    // Anlatının kanalı vurgulanır; dikey çizgi o anki turu işaret eder.
    for (const c in Y) { const on = c === cur?.ch; g.font = `${on ? 560 : 450} ${fs}px "Host Grotesk Variable"`; g.fillStyle = on ? "#1c1b19" : "#1c1b1970"; g.fillText(CH[c], 0, Y[c] + fs * 0.34); }
    if (cur) { const x = X(cur.at); g.strokeStyle = "#1c1b192e"; g.lineWidth = 1; g.beginPath(); g.moveTo(x, h * 0.03); g.lineTo(x, h * 0.97); g.stroke(); }
    const gr = g.createLinearGradient(w * 0.1, 0, w * 0.97, 0); FOIL.forEach(([c, s]) => gr.addColorStop(s, c)); let px, py;
    for (const t of tp.turns) { const x = X(t.at), y = Y[t.ch]; if (px !== undefined) { const past = t.at <= T; g.strokeStyle = past ? gr : "#1c1b1916"; g.lineWidth = past ? Math.max(2, w * 0.0032) : 1; g.beginPath(); g.moveTo(px, py); g.bezierCurveTo((px + x) / 2, py, (px + x) / 2, y, x, y); g.stroke(); } px = x; py = y; }
    for (const t of vis) { const x = X(t.at), y = Y[t.ch], r = Math.max(2, w * (t.who === "me" ? 0.0052 : 0.0036)); if (t === cur) { g.beginPath(); g.arc(x, y, r * 3, 0, 7); g.strokeStyle = "#1c1b1938"; g.lineWidth = 1.2; g.stroke(); } g.beginPath(); g.arc(x, y, r, 0, 7); g.fillStyle = t.who === "me" ? "#1c1b19" : "#fff"; g.fill(); g.lineWidth = 1.4; g.strokeStyle = "#1c1b19"; g.stroke(); }
  }
  go("ticket");
  return { go, get view() { return view; }, frame(lead, now, status) { if (view === "ticket") drawTicket(lead); else if (view === "crash") drawCrash(now); const s = q(".st"); if (s.textContent !== status) s.textContent = status; } };
}
