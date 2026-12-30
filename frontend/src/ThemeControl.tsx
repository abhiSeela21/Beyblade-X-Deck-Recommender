import { useState } from "react"
import { Monitor, Moon, Sun } from "lucide-react"

const icons = { system: Monitor, light: Sun, dark: Moon }
type Theme = keyof typeof icons

export function ThemeControl() {
  const [theme, setTheme] = useState<Theme>(() => {
    const saved = document.documentElement.dataset.theme
    return saved === "dark" || saved === "light" ? saved : "system"
  })
  const Icon = icons[theme]

  function changeTheme(value: Theme) {
    setTheme(value)
    document.documentElement.dataset.theme = value
    try {
      if (value === "system") localStorage.removeItem("beybuilder-theme")
      else localStorage.setItem("beybuilder-theme", value)
    } catch {
      // The active tab still supports manual changes without storage.
    }
  }

  return (
    <label className="relative grid size-11 place-items-center rounded-lg border border-border bg-background focus-within:outline-2 focus-within:outline-ring">
      <Icon aria-hidden="true" className="size-5" />
      <select
        aria-label="Theme"
        className="absolute inset-0 cursor-pointer opacity-0"
        value={theme}
        onChange={event => changeTheme(event.target.value as Theme)}
      >
        <option value="light">Light</option>
        <option value="dark">Dark</option>
        <option value="system">System</option>
      </select>
    </label>
  )
}
