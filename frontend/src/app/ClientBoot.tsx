"use client"

import { useEffect } from "react"

/* service worker registration (production only) — moved from the old main.tsx */
export default function ClientBoot() {
  useEffect(() => {
    if ("serviceWorker" in navigator && location.hostname !== "localhost") {
      window.addEventListener("load", () => navigator.serviceWorker.register("/sw.js").catch(() => {}))
    }
  }, [])
  return null
}
