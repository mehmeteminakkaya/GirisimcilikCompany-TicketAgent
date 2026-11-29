import { defineConfig } from "vite";
export default defineConfig({ base: "./", worker: { format: "es" }, esbuild: { jsx: "automatic", jsxImportSource: "preact" }, oxc: { jsx: { runtime: "automatic", importSource: "preact" } }, build: { target: "es2022", chunkSizeWarningLimit: 1200 } });
