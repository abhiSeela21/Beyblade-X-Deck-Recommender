import type { Config } from "./config"
import { ApiError, createApi } from "./api"

// Use the same pinned, CSP-approved SDK and in-memory persistence as the hosted shell.
const sdk = "https://www.gstatic.com/firebasejs/13.5.1"

export async function googleSignIn(config: Config) {
  if (!config.firebase) throw new Error("Google sign-in is unavailable.")
  try {
    const [firebase, auth] = await Promise.all([
      import(/* @vite-ignore */ `${sdk}/firebase-app.js`),
      import(/* @vite-ignore */ `${sdk}/firebase-auth.js`),
    ])
    const app = firebase.initializeApp(config.firebase)
    try {
      const session = auth.initializeAuth(app, {
        persistence: auth.inMemoryPersistence,
        popupRedirectResolver: auth.browserPopupRedirectResolver,
      })
      try {
        const provider = new auth.GoogleAuthProvider()
        provider.setCustomParameters({ prompt: "select_account" })
        const result = await auth.signInWithPopup(session, provider)
        return await createApi(config).exchangeGoogleToken(await result.user.getIdToken())
      } finally {
        await auth.signOut(session)
      }
    } finally {
      await firebase.deleteApp(app)
    }
  } catch (error) {
    if (error instanceof ApiError && error.status === 429) throw error
    if (error instanceof Error && "code" in error && error.code === "auth/popup-closed-by-user") {
      throw new Error("Sign-in canceled. You can try again.")
    }
    throw new Error("Google sign-in could not be confirmed. Reload to check your session.")
  }
}
