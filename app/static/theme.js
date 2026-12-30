// Apply the preference before stylesheets paint, including on server-rendered pages.
try {
  const theme = localStorage.getItem("beybuilder-theme")
  if (theme === "dark" || theme === "light") {
    document.documentElement.dataset.theme = theme
  }
} catch {
  // With unavailable storage, the CSS color scheme follows the system.
}
