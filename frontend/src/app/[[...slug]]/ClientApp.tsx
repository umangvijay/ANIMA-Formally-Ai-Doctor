"use client"

import dynamic from "next/dynamic"

/* the whole experience is client-side (localStorage auth, SSE, WebGL) —
   Next wraps it as the shell and proxies /api/* to the FastAPI backend */
const App = dynamic(() => import("../../App"), {
  ssr: false,
  loading: () => <div className="route-loader" />,
})

export default function ClientApp() {
  return <App />
}
