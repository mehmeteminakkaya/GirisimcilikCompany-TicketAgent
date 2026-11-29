// Ajan burada çalışır: Python (Pyodide, WebAssembly) ayrı iş parçacığında.
let h, asks = new Map(), n = 0;
const post = (m) => self.postMessage(m);

async function boot(base) {
  const { loadPyodide } = await import(/* @vite-ignore */ new URL("pyodide/pyodide.mjs", base).href);
  const py = await loadPyodide({ indexURL: new URL("pyodide/", base).href });
  py.unpackArchive(await (await fetch(new URL("py/site.zip", base))).arrayBuffer(), "zip", { extractDir: "/app" });
  py.runPython("import sys; sys.path.insert(0, '/app')");
  h = py.pyimport("harness");
  post({ t: "ready", version: py.runPython("sys.version.split()[0]"), leads: JSON.parse(h.leads()) });
}

self.onmessage = async ({ data: m }) => {
  try {
    if (m.t === "boot") await boot(m.base);
    else if (m.t === "gate") post({ t: "gate", id: m.id, res: JSON.parse(await h.gate_check(m.text, m.channel)) });
    else if (m.t === "answer") { asks.get(m.id)?.(m.text); asks.delete(m.id); }
    else if (m.t === "fleet") {
      let buf = [], last = performance.now();
      const flush = () => { if (buf.length) post({ t: "fleet", id: m.id, rows: buf }); buf = []; last = performance.now(); };
      await h.fleet(m.seed, m.n, m.start, m.n, m.step, (s) => { buf.push(JSON.parse(s)); if (performance.now() - last > 60) flush(); });
      flush();
      post({ t: "end", id: m.id });
    } else if (m.t === "run") {
      let buf = [], timer = 0;
      const flush = () => { clearTimeout(timer); timer = 0; if (buf.length) post({ t: "ev", id: m.id, evs: buf }); buf = []; };
      await h.run(JSON.stringify(m.cfg), (s) => { buf.push(JSON.parse(s)); if (buf.length > 40) flush(); },
        (text, channel) => { flush(); return new Promise((ok) => { const q = ++n; asks.set(q, ok); post({ t: "ask", id: m.id, q, text, channel }); }); });
      flush();
      post({ t: "end", id: m.id });
    }
  } catch (e) { post({ t: "fail", id: m.id, kind: m.t, error: String(e) }); }
};
