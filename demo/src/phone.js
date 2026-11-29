// Telefon: müşterinin gördüğü arama, mesaj ve posta. Düğümler kimlikle eşlenir; var olan balon yeniden çizilmez.
import { createFoil } from "./foil.js";
import { stateAt } from "./engine/replay.js";
import { initials, money, KIND } from "./engine/words.js";

const esc = (s) => String(s).replace(/[&<>]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;" })[c]);
export const foilText = (s) => esc(s).replace(/\$\d+(?:[.,]\d+)?/g, (m) => `<i class="fx">${m}</i>`);
const pad = (n) => String(n).padStart(2, "0");
const TICK = '<svg viewBox="0 0 20 12"><path d="M1 6.5 4.5 10 11 2"/><path d="M8 9l1.2 1L16 2"/></svg>';

export function createPhone(el, player, api) {
  el.innerHTML = `<div class="app call on"><div class="who"><b>Köprü</b><span></span></div><canvas></canvas><div class="cc"></div></div>
  <div class="app chat"><div class="hd"><em>K</em><b>Köprü</b></div><div class="msgs"></div><div class="comp"><span></span><i></i></div></div>
  <div class="app mail"><div class="hd"><b>Gelen kutusu</b></div><div class="list"></div></div>
  <div class="wallet"><div class="pass"><img alt="" src="film/flat-full.webp" /><div><b></b><span></span></div></div></div>
  <div class="sheet"><i></i><div></div></div>
  <div class="banner"><em></em><div><b></b><span></span></div></div>
  <form class="type" hidden autocomplete="off"><div class="sug"></div><div class="r"><input maxlength="220" aria-label="Yanıtla" /><button aria-label="Gönder"><svg viewBox="0 0 24 24"><path d="M12 19V6M6 11.5 12 5.5l6 6" /></svg></button></div></form>
  <div class="island"><i></i><span></span></div><div class="clock">9:41</div><div class="homebar"></div>`;
  const q = (s) => el.querySelector(s), foil = createFoil(q(".call canvas")), msgs = q(".msgs"), list = q(".mail .list"), form = q(".type"), input = q(".type input");
  const S = { app: "voice", since: 0, lead: null, cap: "", wt: 0, bt: 0, tape: null, pin: "", pinT: 0, hold: 0, mail: -1 };
  const chat = new Map(), mail = new Map();

  form.onsubmit = (e) => { e.preventDefault(); const t = input.value.trim(); if (!t) return; input.value = ""; api.answer(t); };
  q(".sug").onclick = (e) => { const b = e.target.closest("button"); if (b) api.answer(b.textContent); };
  q(".sheet").onclick = () => q(".sheet").classList.remove("on");
  q(".wallet").onclick = () => q(".wallet").classList.remove("on");
  el.addEventListener("click", (e) => { const b = e.target.closest("[data-turn]"); if (b) proof(+b.dataset.turn); });

  function proof(id) {
    const t = player.tape.value.turns[id];
    if (!t?.cards?.length) return;
    const c = t.cards.find((x) => x.kind === "quote" || x.kind === "order") || t.cards[0], r = c.record || {}, v = r.final_price_usd ?? r.amount_usd;
    q(".sheet > div").innerHTML = `<svg viewBox="0 0 320 120" class="wm"><path d="M10 92H310M70 20V112M250 20V112M10 92 70 20Q160 150 250 20L310 92"/></svg><span>${KIND[c.kind] || c.kind}</span><b>${v !== undefined ? money(v) : esc(r.q || r.question || c.ref)}</b><p>${esc(r.a || r.answer || c.ref)}</p>`;
    q(".sheet").classList.add("on");
  }
  function open(ch, now) {
    if (S.app === ch) return;
    S.app = ch; S.since = now;
    for (const [n, c] of [["call", "voice"], ["chat", "whatsapp"], ["mail", "email"]]) q("." + n).classList.toggle("on", c === ch);
    q(".sheet").classList.remove("on"); if (ch === "email") q(".banner").classList.remove("on");
    if (ch === "whatsapp") msgs.scrollTop = msgs.scrollHeight;
  }
  function notify(t) {
    const b = q(".banner"); b.querySelector("em").className = "email"; b.querySelector("b").textContent = t.subject || "Köprü"; b.querySelector("span").textContent = t.text.replace(/\s+/g, " ").slice(0, 60);
    b.classList.add("on"); clearTimeout(S.bt); S.bt = setTimeout(() => b.classList.remove("on"), 3400);
  }
  q(".banner").onclick = () => pin("email");
  function pin(ch) { S.pin = ch; S.pinT = performance.now() + 7000; }
  function clear() { S.mail = -1; S.pinT = 0; chat.clear(); mail.clear(); msgs.replaceChildren(); list.replaceChildren(); S.cap = ""; q(".cc").replaceChildren(); q(".sheet").classList.remove("on"); q(".banner").classList.remove("on"); }
  const bottom = () => msgs.scrollTo({ top: msgs.scrollHeight, behavior: "smooth" });

  function syncChat(all, T) {
    // Müşteri kendi telefonunda yazarken balon değil, yazı kutusu dolar.
    const w = all.find((t) => t.who === "them" && T < t.at), turns = all.filter((t) => t !== w);
    const typed = w ? w.text.slice(0, Math.ceil(w.text.length * Math.min(1, (T - (w.at - w.lead)) / (w.lead * 0.85)))) : "";
    const cs = q(".comp span"); if (cs.textContent !== typed) { cs.textContent = typed; q(".comp").classList.toggle("on", !!typed); cs.scrollTop = cs.scrollHeight; }
    const keep = new Set(turns.map((t) => t.id));
    for (const [id, n] of chat) if (!keep.has(id)) { n.remove(); chat.delete(id); }
    let added = false;
    for (const t of turns) {
      let n = chat.get(t.id);
      const typing = stateAt(t, T) === "typing";
      if (!n) { n = document.createElement("div"); n.className = "bub " + t.who; n._s = ""; chat.set(t.id, n); msgs.append(n); added = true; }
      const s = typing ? "dots" : "text";
      if (n._s !== s) { n._s = s; n.classList.toggle("dots", typing); n.innerHTML = typing ? "<i></i><i></i><i></i>" : foilText(t.text) + (t.who === "them" ? TICK : ""); if (!typing && t.cards?.length) n.dataset.turn = t.id; added = true; }
    }
    if (added) bottom();
  }
  function syncMail(turns, lead) {
    const keep = new Set(turns.map((t) => t.id));
    for (const [id, n] of mail) if (!keep.has(id)) { n.remove(); mail.delete(id); }
    for (const t of turns) {
      if (mail.has(t.id)) continue;
      const n = document.createElement("article"); n.className = t.who; if (t.cards?.length) n.dataset.turn = t.id;
      n.innerHTML = `<div class="f"><em>${t.who === "me" ? "K" : initials(lead?.name)}</em><b>${t.who === "me" ? "Köprü" : "Sen"}</b></div>${t.subject ? `<h4>${esc(t.subject)}</h4>` : ""}<p>${foilText(t.text)}</p>`;
      mail.set(t.id, n); list.prepend(n); list.scrollTo({ top: 0, behavior: "smooth" });
    }
  }

  return {
    pin,
    ask(on, ch, sug = []) {
      form.hidden = !on; el.classList.toggle("typing", !!on);
      if (on) { q(".sug").innerHTML = sug.map((s) => `<button type="button">${esc(s)}</button>`).join(""); input.placeholder = { voice: "Yanıtla", whatsapp: "Mesaj", email: "E-postayı yanıtla" }[ch]; input.focus({ preventScroll: true }); bottom(); }
    },
    pass(order, lead, tier) { clearTimeout(S.wt); q(".pass b").textContent = money(order.amount_usd); q(".pass span").textContent = `${tier}, ${lead?.name || ""}`; q(".wallet").classList.add("on"); S.wt = setTimeout(() => q(".wallet").classList.remove("on"), 4200); },
    unpass() { clearTimeout(S.wt); q(".wallet").classList.remove("on"); },
    frame(lead, now) {
      const T = player.T.value, tp = player.tape.value;
      if (S.tape !== tp || S.lead !== lead?.id) { S.tape = tp; S.lead = lead?.id; clear(); open("voice", 0); S.since = 0; }
      const turns = tp.turns.filter((t) => T >= t.at - t.lead + 250), shown = turns.filter((t) => T >= t.at), lastCh = shown.at(-1)?.ch || "voice";
      // Ekran kanallar arasında gidip gelmez: mesajlaşma açıldıysa orada kalır, posta bildirim olarak düşer,
      // posta kutusu ancak konuşma bitince (ya da dokununca) açılır.
      const asked = api.askChannel(), ended0 = tp.done && T >= tp.end - 60 && !player.live.value, has = (c) => shown.some((t) => t.ch === c);
      const natural = lastCh === "email" && S.app === "email" ? "email" : lastCh === "voice" ? "voice" : has("whatsapp") ? (ended0 && has("email") && now > S.hold ? "email" : "whatsapp") : "email";
      const want = asked || (now < S.pinT ? S.pin : natural);
      if (!ended0) S.hold = now + 2600;
      if (want !== S.app && (asked || now < S.pinT || now - S.since > 1500)) open(want, now);
      const nm = shown.findLast((t) => t.ch === "email" && t.who === "me"), nid = nm ? nm.id : -1;
      if (nid !== S.mail) { if (nid > S.mail && T - nm.at < 900 && S.app !== "email") notify(nm); S.mail = nid; }
      // arama
      const c = tp.turns.find((t) => t.ch === "voice" && T >= t.at && T < t.at + t.dur + 200), ended = tp.callEnd !== undefined && T >= tp.callEnd, started = tp.callStart !== undefined && T >= tp.callStart;
      const sec = Math.max(0, Math.floor(((ended ? tp.callEnd : T) - (tp.callStart ?? T)) / 1000)), clock = `${pad(Math.floor(sec / 60))}:${pad(sec % 60)}`;
      const stt = !started ? "seni arıyor" : ended ? "Görüşme bitti" : clock, se = q(".call .who span"); if (se.textContent !== stt) se.textContent = stt;
      foil.set(c ? 1 : started && !ended ? 0.12 : 0.04, c?.who === "them" ? 0.82 : 0);
      if (c) {
        const parts = c.text.match(/[^.!?;]+[.!?;]*\s*/g) || [c.text], pr = Math.min(0.999, (T - c.at) / c.dur) * c.text.length; let acc = 0, i = 0;
        while (i < parts.length - 1 && acc + parts[i].length < pr) acc += parts[i++].length;
        const words = parts[i].trim().split(" "), on = Math.ceil(Math.max(0, (pr - acc) / Math.max(1, parts[i].length)) * words.length), k = c.id + ":" + i;
        if (S.cap !== k) { S.cap = k; q(".cc").innerHTML = `<p class="${c.who}">${words.map((w) => `<span class="o">${foilText(w)}</span>`).join(" ")}</p>`; }
        q(".cc").querySelectorAll("span").forEach((s, j) => s.classList.toggle("o", j >= on));
      } else if (S.cap && (ended || !tp.turns.length)) { S.cap = ""; q(".cc").replaceChildren(); }
      syncChat(turns.filter((t) => t.ch === "whatsapp"), T);
      syncMail(shown.filter((t) => t.ch === "email"), lead);
      const calling = started && !ended && S.app !== "voice", think = turns.some((t) => t.who === "me" && stateAt(t, T) === "typing"), ic = "island" + (calling ? " wide" : think ? " think" : "");
      if (q(".island").className !== ic) q(".island").className = ic;
      const it = calling ? clock : ""; if (q(".island span").textContent !== it) q(".island span").textContent = it;
    },
  };
}
