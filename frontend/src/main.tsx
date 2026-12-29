import { StrictMode } from "react"
import { createRoot } from "react-dom/client"
import { App } from "./App"
import { readConfig } from "./config"

const root = document.getElementById("root")
if (!root) throw new Error("Missing BeyBuilder root")

createRoot(root).render(
  <StrictMode>
    <App config={readConfig()} />
  </StrictMode>,
)
