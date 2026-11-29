// Olay kaydı -> zaman çizelgesi. Ekrandaki her şey (olaylar, T) ikilisinin saf fonksiyonudur; bu yüzden geri sarılabilir.
import { signal, computed } from "@preact/signals";

const SPEAK = 34; // harf başına ms (sesli okuma temposu)
const speakMs = (t) => Math.max(700, t.length * SPEAK);

/** Ham olaylardan konuşma turları, istekler ve durum anlık görüntüleri çıkarır. */
export class Tape {
  constructor() {
    this.turns = []; this.reqs = []; this.ctxs = []; this.marks = []; this.patches = []; this.events = []; this.sys = [];
    this.pairs = []; this.done = null; this.end = 0; this.raw = 0; this.first = null;
    this._pend = {}; this._model = {}; this._u = {}; this._clock = 0; this._holdKeys = new Set();
  }
  push(evs, now = 0, human = false) {
    for (const e of evs) this._one(e, now, human);
    this.end = Math.max(this.end, this._clock);
  }
  _turn(t) {
    t.id = this.turns.length; t.at = this._clock;
    t.dur = t.ch === "voice" ? speakMs(t.text) : t.who === "them" ? 500 : 900;
    t.lead = t.ch === "voice" ? 260 : t.who === "them" ? 1300 : 1100; // yazıyor... süresi
    const prev = this.turns.at(-1);
    if (prev && prev.ch !== t.ch) t.lead += 1500; // kanal değişince ekran bir nefes durur
    t.at += t.lead;
    this._clock = t.at + t.dur + (t.ch === "voice" ? 180 : 500);
    this.turns.push(t);
    this.marks.push({ at: t.at, kind: t.ch, who: t.who, turn: t.id });
    return t;
  }
  _agent(ch, text, extra = {}) {
    const p = this._pend[ch] || {}, m = this._model[ch];
    this._pend[ch] = null; this._model[ch] = null;
    return this._turn({ who: "me", ch, text, cards: p.cards || [], moves: p.moves || [], u: this._u[ch], replyMs: p.ms, model: m, ...extra });
  }
  _one(e, now, human) {
    this.raw++;
    this._clock = Math.max(this._clock, now);
    const at = this._clock;
    if (e.t === "trace") {
      const d = e.data;
      if (e.kind === "reply") {
        const p = this._pend[d.channel];
        this._pend[d.channel] = p ? { cards: [...p.cards, ...d.cards.filter((c) => !p.cards.some((o) => o.ref === c.ref && o.kind === c.kind))], moves: [...p.moves, ...d.moves], ms: e.ms } : { cards: d.cards || [], moves: d.moves || [], ms: e.ms };
      } else if (e.kind === "understand") {
        this._u[d.channel] = { ...d.u, _text: d.text, _ms: e.ms, _pending: d.pending };
        const t = [...this.turns].reverse().find((x) => x.who === "them" && x.ch === d.channel && !x.u);
        if (t) t.u = this._u[d.channel];
      } else if (e.kind === "ack") { for (const ch in this._model) if (this._model[ch]?.ack === d.ack) this._model[ch].ok = true; }
      else if (["verifier_block", "contact_skipped", "skip", "repeat_avoided", "voice_failed", "BLOCKED_BY_SERVER", "safe_fallback"].includes(e.kind)) { this.sys.push({ at, kind: e.kind, data: d }); this.marks.push({ at, kind: "sys" }); }
      else if (e.kind === "commerce") this.sys.push({ at, kind: "commerce", data: d, quiet: true });
    } else if (e.t === "model") this._model[e.channel] = { ack: e.ack, ok: false };
    else if (e.t === "agent_says") { if (e.channel === "voice") this._agent("voice", e.text, { spoken: true }); }
    else if (e.t === "inbound") {
      if (e.first) this.first = e.text;
      this._turn({ who: "them", ch: e.channel, text: e.text, msgId: e.id, replyTo: e.reply_to });
    } else if (e.t === "pair") this.pairs.push([e.agent, e.text, this.turns.length]);
    else if (e.t === "ctx") this.ctxs.push({ at, ctx: e.ctx });
    else if (e.t === "status") { const t = this.turns.find((x) => x.msgId === e.id); if (t) (t.status ||= []).push({ at, s: e.status }); else (this._early ||= []).push({ id: e.id, at, s: e.status }); }
    else if (e.t === "event") this.events.push({ at, type: e.type, seq: e.seq, id: e.id });
    else if (e.t === "req") {
      const r = { at, m: e.m, p: e.p, s: e.s, key: e.key, code: e.code, lost: e.lost, replayed: e.replayed, orders: e.orders, n: e.n, ms: e.ms, body: e.body, res: e.res };
      this.reqs.push(r);
      this.marks.push({ at, kind: e.m === "GET" ? "get" : "post", bad: e.lost || e.s >= 400 });
      this._clock += e.m === "GET" ? 14 : 70;
      if (e.m === "POST" && e.s && e.s < 400 && !e.replayed) {
        if (e.p.endsWith("/turns") && !human) this._agent("voice", e.body.text, { key: e.key, req: r });
        else if (e.p.endsWith("/turns")) { const t = [...this.turns].reverse().find((x) => x.spoken && x.text === e.body.text); if (t) { t.key = e.key; t.req = r; } }
        else if (e.p === "/messages") {
          const t = this._agent(e.body.channel, e.body.text, { key: e.key, req: r, msgId: e.res?.message_id, thread: e.res?.thread_id, subject: e.body.subject, replyTo: e.body.in_reply_to });
          for (const x of this._early || []) if (x.id === t.msgId) (t.status ||= []).push({ at: t.at, s: x.s });
        } else if (e.p === "/simulations/start") this.callStart ??= at;
        else if (/\/simulations\/.+\/end/.test(e.p)) { this.callEnd = this._clock; this._clock += 500; }
      }
      if (e.m === "PATCH" && e.s < 400) this.patches.push({ at, body: e.body });
    } else if (["crash", "restart", "inject", "error", "wait"].includes(e.t)) { this.sys.push({ at, kind: e.t, data: e }); if (e.t !== "wait") this.marks.push({ at, kind: "sys" }); this._clock += 250; }
    else if (e.t === "done") { this.done = { at: this._clock, ...e }; this._clock += 400; }
  }
}

/** Oynatıcı: T saatini yürütür. */
export function createPlayer() {
  const tape = signal(new Tape()), T = signal(0), playing = signal(false), speed = signal(1), ver = signal(0), live = signal(false);
  let last = 0, raf = 0;
  const tick = (now) => {
    raf = requestAnimationFrame(tick);
    const dt = Math.min(100, now - last); last = now;
    if (!playing.value) return;
    const end = tape.value.end;
    if (T.value >= end) { if (!live.value) playing.value = false; return; }
    T.value = Math.min(end, T.value + dt * speed.value);
  };
  return {
    tape, T, playing, speed, ver, live,
    turns: computed(() => { ver.value; const t = T.value; return tape.value.turns.filter((x) => t >= x.at - x.lead + 200); }),
    ctx: computed(() => { ver.value; const t = T.value; let c = null; for (const x of tape.value.ctxs) { if (x.at > t) break; c = x.ctx; } return c; }),
    start() { if (!raf) { last = performance.now(); raf = requestAnimationFrame(tick); } },
    stop() { cancelAnimationFrame(raf); raf = 0; },
    load(evs, { play = true, at = 0 } = {}) { const t = new Tape(); t.push(evs); live.value = false; tape.value = t; T.value = at; ver.value++; playing.value = play; },
    begin() { tape.value = new Tape(); T.value = 0; live.value = true; ver.value++; playing.value = true; },
    append(evs) { tape.value.push(evs, T.value, true); ver.value++; },
    finish() { live.value = false; },
    toggle() { if (!playing.value && T.value >= tape.value.end) T.value = 0; playing.value = !playing.value; },
    seek(t) { T.value = Math.max(0, Math.min(tape.value.end, t)); },
    step(d) { const ts = tape.value.turns.map((x) => x.at), t = T.value; const next = d > 0 ? ts.find((x) => x > t + 5) : [...ts].reverse().find((x) => x < t - 5); playing.value = false; T.value = next ?? (d > 0 ? tape.value.end : 0); },
  };
}
export const stateAt = (t, T) => (T < t.at ? "typing" : T < t.at + t.dur ? "speaking" : "done");
export const statusAt = (t, T) => { let s = null; for (const x of t.status || []) if (x.at <= T) s = x.s; return s || (t.who === "me" ? "queued" : null); };
