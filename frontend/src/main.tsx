import { StrictMode } from "react"
import { createRoot } from "react-dom/client"
import "./styles.css"
import App from "./App"

if ("serviceWorker" in navigator && location.hostname !== "localhost") {
  window.addEventListener("load", () => navigator.serviceWorker.register("/sw.js").catch(() => {}))
}

// stale-bundle guard: if the open tab predates the last build, reload once
const bundle = document.querySelector('script[type="module"]')?.getAttribute("src") || "dev"
const stored = localStorage.getItem("vl_bundle")
if (stored && stored !== bundle && !sessionStorage.getItem("vl_reloading")) {
  sessionStorage.setItem("vl_reloading", "1")
  localStorage.setItem("vl_bundle", bundle)
  location.reload()
} else {
  sessionStorage.removeItem("vl_reloading")
  localStorage.setItem("vl_bundle", bundle)
}

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <App />
  </StrictMode>,
)
