import { fileURLToPath } from "node:url"
import react from "@vitejs/plugin-react"
import { defineConfig } from "vite"
import type { Config } from "./src/config"

const backend = "http://127.0.0.1:8000"
const developmentRules = {
  verified: false,
  source_url: "https://worldbeyblade.org/rules/beyblade-x-rules/",
  note: "Development preview only.",
  reviewed_on: "",
}

function ruleScript(id: string, rules: Config["rules"]) {
  return {
    tag: "script",
    attrs: { id, type: "application/json" },
    children: JSON.stringify(rules),
  }
}

export default defineConfig({
  base: "./",
  resolve: { alias: { "@": fileURLToPath(new URL("./src", import.meta.url)) } },
  plugins: [
    react(),
    {
      name: "beybuilder-dev-shell",
      apply: "serve",
      // Match the FastAPI preview and restore the saved theme before React mounts.
      transformIndexHtml() {
        return [
          { tag: "script", attrs: { src: "/static/theme.js" }, injectTo: "head-prepend" },
          ruleScript("rules-config", {
            ...developmentRules,
            id: "wbo-x-3on3-assemblies-2026-12-17",
            name: "WBO X 3on3 · development preview",
          }),
          ruleScript("draft-rules-config", {
            ...developmentRules,
            id: "wbo-x-assembly-draft-1",
            name: "WBO X 3on3 · assembly preview (draft)",
          }),
        ]
      },
    },
  ],
  server: {
    proxy: {
      "/static": backend,
      "/parts": backend,
      "/evidence": backend,
      "/inventory/import": backend,
      "/recommendations": backend,
      "/api/meta": backend,
    },
  },
  build: { manifest: true },
})
