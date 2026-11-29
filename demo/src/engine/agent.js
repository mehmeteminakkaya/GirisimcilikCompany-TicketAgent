// İşçilerle konuşan ince istemci: bir ana işçi (görüşme, gişe) ve isteğe bağlı bir filo.
import { signal } from "@preact/signals";

const base = () => new URL(import.meta.env.BASE_URL, location.href.split("#")[0]).href;
const spawn = () => new Worker(new URL("./py.worker.js", import.meta.url), { type: "module" });
export const runtime = signal({ state: "loading" });
export const leads = signal([]);

const runs = new Map(), gates = new Map();
let seq = 0, main, ok, no;
export const ready = new Promise((a, b) => { ok = a; no = b; });
ready.catch(() => {});

export function boot() {
  if (main) return;
  main = spawn();
  main.onerror = (e) => { runtime.value = { state: "error", error: e.message }; no(new Error(e.message)); };
  main.onmessage = ({ data: m }) => {
    const r = runs.get(m.id);
    if (m.t === "ready") { leads.value = m.leads; runtime.value = { state: "on", version: m.version }; ok(m); }
    else if (m.t === "ev") r?.on(m.evs);
    else if (m.t === "ask") { const back = (text) => main.postMessage({ t: "answer", id: m.q, text }); r?.ask ? Promise.resolve(r.ask(m.text, m.channel)).then(back) : back(""); }
    else if (m.t === "gate") { gates.get(m.id)?.(m.res); gates.delete(m.id); }
    else if (m.t === "end") { r?.done(); runs.delete(m.id); }
    else if (m.t === "fail") {
      if (m.kind === "boot") { runtime.value = { state: "error", error: m.error }; no(new Error(m.error)); }
      else if (r) { r.on([{ t: "error", text: m.error, ms: 0 }]); r.done(); runs.delete(m.id); }
      else gates.get(m.id)?.({ error: m.error });
    }
  };
  main.postMessage({ t: "boot", base: base() });
}

export async function run(cfg, on, ask) {
  await ready;
  const id = ++seq;
  return new Promise((done) => { runs.set(id, { on, ask, done }); main.postMessage({ t: "run", id, cfg }); });
}
/** Tüm olayları bir kerede toplar. */
export async function record(cfg, ask) {
  const all = [];
  await run(cfg, (e) => all.push(...e), ask);
  return all;
}
export async function gate(text, channel = "whatsapp") {
  await ready;
  const id = ++seq;
  return new Promise((done) => { gates.set(id, done); main.postMessage({ t: "gate", id, text, channel }); });
}

// ---------------------------------------------------------------- filo
// Arayüz akıcı kalsın diye telefonda bir, bilgisayarda en çok üç işçi; işçiler yalnızca canlı koşuda açılır.
export const fleetSize = matchMedia("(pointer: coarse)").matches ? 1 : Math.max(1, Math.min(3, (navigator.hardwareConcurrency || 4) - 4));
export const fleetReady = signal(0);
let crew = null;
export function warmFleet() {
  if (crew) return crew;
  crew = Array.from({ length: fleetSize }, () => {
    const w = spawn();
    w.boot = new Promise((res, rej) => { w.onmessage = ({ data: m }) => { if (m.t === "ready") { fleetReady.value++; res(); } else if (m.t === "fail") rej(new Error(m.error)); }; });
    w.postMessage({ t: "boot", base: base() });
    return w;
  });
  return crew;
}
let fleetRun = 0;
export async function fleet(seed, n, onRows) {
  const id = ++fleetRun;
  await Promise.all(warmFleet().map(async (w, k) => {
    await w.boot;
    await new Promise((res, rej) => {
      w.onmessage = ({ data: m }) => { if (m.id !== id) return; if (m.t === "fleet") onRows(m.rows); else if (m.t === "end") res(); else if (m.t === "fail") rej(new Error(m.error)); };
      w.postMessage({ t: "fleet", id, seed, n, start: k, step: fleetSize });
    });
  }));
}
