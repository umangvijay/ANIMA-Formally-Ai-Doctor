/* Theme packs — each pack is a full visual identity: CSS token overrides
   (styles.css [data-pack] blocks) + a 3D hero scene (SceneCanvas). */
import { useEffect, useState } from "react"

export type PackId = "deepscan" | "garden"

export const PACKS: { id: PackId; name: string; blurb: string; hue: string }[] = [
  { id: "deepscan", name: "Deep Scan", blurb: "monochrome MRI console · the body as data", hue: "#cfc9ba" },
  { id: "garden", name: "Vitalis Garden", blurb: "bioluminescent cellular field", hue: "#2ce6b8" },
]

const KEY = "vl_pack"

export function applyPack(id: PackId) {
  document.documentElement.setAttribute("data-pack", id)
}

export function getPack(): PackId {
  const saved = localStorage.getItem(KEY)
  if (saved === "garden" || saved === "deepscan") return saved
  if (saved === "orrery") {
    // pack removed — migrate to the new default
    localStorage.setItem(KEY, "deepscan")
    return "deepscan"
  }
  return "deepscan"
}

export function setPack(id: PackId) {
  localStorage.setItem(KEY, id)
  applyPack(id)
  window.dispatchEvent(new CustomEvent("vl-pack-change", { detail: id }))
}

export function usePack(): PackId {
  const [pack, setLocal] = useState<PackId>(getPack())
  useEffect(() => {
    const onChange = (e: Event) => setLocal((e as CustomEvent<PackId>).detail)
    window.addEventListener("vl-pack-change", onChange)
    return () => window.removeEventListener("vl-pack-change", onChange)
  }, [])
  return pack
}

applyPack(getPack())
