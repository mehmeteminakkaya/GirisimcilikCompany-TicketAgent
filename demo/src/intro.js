// Giriş filmi: gerçek video (donanım çözücü oynatır). Kaydırma, dokunma ya da tuş bir sonraki durağa kadar oynatır.
const FPS = 30;
export const STOPS = [0, 121, 269, 323]; // kare numaraları; tools/video.py ile aynı
export const LIVE = STOPS.length; // son duraktan sonrası canlı ürün

export function createIntro(stage, { onstop, onleave, onload }) {
  stage.insertAdjacentHTML("afterbegin", '<video class="film" muted playsinline preload="auto" disableremoteplayback></video><img class="still" alt="" />');
  const v = stage.querySelector("video.film"), still = stage.querySelector("img.still");
  v.muted = true;
  let at = 0, goal = 0, moving = false, ready = false, failed = false, kind = "", token = 0, stills = [], wait = 0;
  const time = (i) => (STOPS[i] + 0.5) / FPS;

  function load() {
    const k = stage.clientWidth < stage.clientHeight ? "dik" : "yatay";
    if (k === kind) return;
    kind = k; ready = false; failed = false;
    stills = STOPS.map((_, i) => { const m = new Image(); m.src = `video/${k}-${i}.jpg`; return m; });
    show(Math.min(at, LIVE - 1));
    const mine = k;
    fetch(`video/${k}.mp4`).then(async (r) => {
      if (!r.ok) throw new Error(r.status);
      const total = +r.headers.get("content-length") || 0, parts = []; let got = 0;
      for (const rd = r.body.getReader(); ;) { const { done, value } = await rd.read(); if (done) break; parts.push(value); got += value.length; if (total) onload(Math.min(0.98, got / total)); }
      return URL.createObjectURL(new Blob(parts, { type: "video/mp4" }));
    }).catch(() => `video/${k}.mp4`).then((src) => {
      if (mine !== kind) return;
      v.onloadeddata = () => { ready = true; v.currentTime = time(Math.min(at, LIVE - 1)); onload(1); if (goal !== at) run(); };
      v.onerror = () => { failed = true; ready = false; moving = false; onload(1); if (goal > at) jump(goal); };
      v.src = src; v.load();
    });
  }
  function show(i) { still.src = stills[i].src; still.classList.add("on"); }
  /** Durağa vardığında: video durur, keskin durak resmi üstüne gelir. */
  function arrive(i) {
    moving = false; at = i; v.pause(); v.playbackRate = 1;
    show(i); onstop(i);
  }
  function run() {
    if (goal <= at) return;
    // Video yoksa ya da henüz inmediyse ziyaretçi takılıp kalmaz: durak resmine geçilir.
    if (failed) return jump(goal);
    if (!ready) { clearTimeout(wait); wait = setTimeout(() => !ready && goal > at && jump(goal), 2500); return; }
    if (moving) { v.playbackRate = 2.2; return; }
    moving = true; onleave(at);
    const my = ++token, from = at;
    const begin = () => {
      if (my !== token) return;
      v.play().then(() => {
        const watch = () => {
          if (my !== token) return;
          still.classList.remove("on");
          const next = STOPS.findIndex((f, i) => i > at && v.currentTime >= f / FPS);
          if (next > 0) { if (next >= goal) return arrive(next); at = next; }
          if (v.ended) return arrive(LIVE - 1);
          requestAnimationFrame(watch);
        };
        if (v.requestVideoFrameCallback) v.requestVideoFrameCallback(watch); else requestAnimationFrame(watch);
      }).catch(() => { if (my === token) arrive(goal); }); // otomatik oynatma kapalıysa durak resmine geçer
    };
    if (Math.abs(v.currentTime - time(from)) > 0.05) { v.onseeked = () => { v.onseeked = null; begin(); }; v.currentTime = time(from); }
    else begin();
  }
  function jump(i) {
    token++; moving = false; at = goal = i; v.pause(); v.playbackRate = 1;
    show(i); if (ready) v.currentTime = time(i);
    onstop(i);
  }
  load();
  return {
    load,
    /** Bir sonraki durağa oynar; son duraktaysa false döner (canlı ürüne geçilir). */
    next() {
      if (!moving && at >= LIVE - 1) return false;
      goal = Math.min(LIVE - 1, (moving ? goal : at) + 1);
      run();
      return true;
    },
    prev() { jump(Math.max(0, (moving ? at + 1 : at) - 1)); },
    jump,
    /** Canlı ürün açıkken video tamamen durur. */
    stop() { token++; moving = false; v.pause(); },
    get at() { return at; },
    get moving() { return moving; },
    get ready() { return ready; },
  };
}
