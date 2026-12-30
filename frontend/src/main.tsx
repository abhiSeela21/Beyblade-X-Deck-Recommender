import { StrictMode } from "react"
import { QueryClientProvider } from "@tanstack/react-query"
import { createRoot } from "react-dom/client"
import { App } from "./App"
import { readConfig } from "./config"
import { createQueryClient } from "./query"

const root = document.getElementById("root")
if (!root) throw new Error("Missing BeyBuilder root")

createRoot(root).render(
  <StrictMode>
    <QueryClientProvider client={createQueryClient()}>
      <App config={readConfig()} />
    </QueryClientProvider>
  </StrictMode>,
)
