// Ajanı (agent/src/kopru + fake_sandbox) ve saf-Python bağımlılıklarını tek zip'e koyar; Pyodide'ı yerele kopyalar.
import { execFileSync } from "node:child_process";
import { cpSync, mkdirSync, statSync } from "node:fs";
mkdirSync("public/pyodide", { recursive: true }); mkdirSync("public/py", { recursive: true });
for (const f of ["pyodide.mjs", "pyodide.asm.mjs", "pyodide.asm.wasm", "python_stdlib.zip", "pyodide-lock.json"])
  cpSync(`node_modules/pyodide/${f}`, `public/pyodide/${f}`);
execFileSync("python", ["tools/pack.py"], { stdio: "inherit" });
console.log("site.zip", (statSync("public/py/site.zip").size / 1024).toFixed(0), "KB");
