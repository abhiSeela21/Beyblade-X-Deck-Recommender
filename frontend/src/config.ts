type Rules = {
  id: string
  name: string
  note: string
  verified: boolean
  source_url: string
  reviewed_on: string
}

type FirebaseConfig = {
  projectId: string
  authDomain: string
  apiKey: string
  appId: string
}

export type Config = {
  hosted: boolean
  lanSync: boolean
  rules: Rules
  draftRules: Rules
  firebase: FirebaseConfig | null
}

function readJson<T>(id: string): T {
  const source = document.getElementById(id)?.textContent
  if (!source) throw new Error("Missing BeyBuilder configuration")
  return JSON.parse(source)
}

export function readConfig(): Config {
  const hosted = document.body.hasAttribute("data-hosted")
  return {
    hosted,
    lanSync: document.body.hasAttribute("data-lan-sync"),
    rules: readJson("rules-config"),
    draftRules: readJson("draft-rules-config"),
    firebase: hosted ? readJson("firebase-config") : null,
  }
}
