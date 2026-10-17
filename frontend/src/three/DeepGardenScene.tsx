import { useEffect, useMemo, useRef, useState } from "react"
import { Canvas, useFrame } from "@react-three/fiber"
import { Html, Instance, Instances, MeshDistortMaterial, Sparkles } from "@react-three/drei"
import { Bloom, EffectComposer } from "@react-three/postprocessing"
import * as THREE from "three"
import { sweepStore, useDarkScene, useSceneInput } from "./SceneCanvas"

/* DEEP GARDEN — the merged identity: the clinical scan machinery of Deep
   Scan carrying a living, bioluminescent specimen from Vitalis Garden.
   What you are looking at:
   · The wireframe cylinder is the body treated as DATA: sliced into verifiable
     layers, exactly like the deterministic report extractor (35+ parameters,
     every value traceable to the source). Nothing decorative is colored —
     only signals are.
   · The sweeping ring is the ENGINE: self-heal and self-evolve loops that
     never stop checking (index, database, providers) — visible as motion.
   · The particle cloud is the KNOWLEDGE INDEX (8,000+ chunks) that every
     answer is grounded in.
   · The suspended specimen is the PERSON at the center, held safely.
   · The amber point is the FLAG: the one warm signal in monochrome data —
     the abnormal value the extractor surfaces. Click it to focus.
   Bone-on-black is the radiology PACS-console aesthetic; in day theme it
   becomes a printed film on a light-box. */

const SLICES = 42
const RADIUS = 1.7
const HEIGHT = 3.2

type Marker = { label: string; pos: [number, number, number]; color: string }

const MARKERS: Marker[] = [
  { label: "HEART", pos: [0.6, 0.64, 0.49], color: "#e07a5f" },
  { label: "LUNGS", pos: [-0.72, 0.91, -0.23], color: "#8fbc98" },
  { label: "LIVER", pos: [0.56, -0.49, -0.58], color: "#d08a3e" },
  { label: "BRAIN", pos: [-0.12, 1.05, 0.29], color: "#d9c9a8" },
]

/* Ambient dust outside the volume — depth cue so the scene reads as a room,
   not a cutout. */
function Dust({ dark }: { dark: boolean }) {
  const pts = useRef<THREE.Points>(null)
  const positions = useMemo(() => {
    const arr = new Float32Array(320 * 3)
    for (let i = 0; i < 320; i++) {
      const r = 3.4 + Math.random() * 4.4
      const theta = Math.random() * Math.PI * 2
      const phi = Math.acos(2 * Math.random() - 1)
      arr[i * 3] = r * Math.sin(phi) * Math.cos(theta)
      arr[i * 3 + 1] = (Math.random() - 0.5) * 5.6
      arr[i * 3 + 2] = r * Math.sin(phi) * Math.sin(theta)
    }
    return arr
  }, [])
  useFrame(({ clock }) => {
    if (pts.current) pts.current.rotation.y = clock.elapsedTime * 0.012
  })
  return (
    <points ref={pts}>
      <bufferGeometry>
        <bufferAttribute attach="attributes-position" args={[positions, 3]} />
      </bufferGeometry>
      <pointsMaterial
        size={2}
        sizeAttenuation={false}
        color={dark ? "#8f8a7c" : "#8b877a"}
        transparent
        opacity={dark ? 0.4 : 0.35}
        blending={THREE.AdditiveBlending}
        depthWrite={false}
      />
    </points>
  )
}

function useSliceHud() {
  // writes the live slice index into the hero HUD without React re-renders
  return (fraction: number) => {
    const el = document.getElementById("hud-slice")
    if (el) {
      const n = Math.max(1, Math.min(SLICES, Math.round(fraction * SLICES)))
      el.textContent = `SLICE ${String(n).padStart(3, "0")}/${SLICES}`
    }
  }
}

function ScanRing({ dark, roiY }: { dark: boolean; roiY: number }) {
  const ring = useRef<THREE.Group>(null)
  const ringMat = useRef<THREE.MeshBasicMaterial>(null)
  const writeSlice = useSliceHud()
  const lastThrottle = useRef(0)

  useFrame(({ clock }) => {
    const g = ring.current
    if (!g) return
    const t = clock.elapsedTime
    const speed = sweepStore.get()
    // ping-pong sweep so the scan travels down and back like a real gantry
    const cycle = (Math.sin(t * 0.42 * speed) + 1) / 2
    const y = -HEIGHT / 2 + cycle * HEIGHT
    g.position.y = y
    const near = Math.abs(y - roiY) < 0.22
    if (ringMat.current) {
      const target = near ? 1.0 : dark ? 0.92 : 0.8
      ringMat.current.opacity = THREE.MathUtils.damp(ringMat.current.opacity, target, 6, 0.016)
    }
    if (t - lastThrottle.current > 0.12) {
      lastThrottle.current = t
      writeSlice(cycle)
    }
  })

  return (
    <group ref={ring}>
      <mesh rotation={[-Math.PI / 2, 0, 0]}>
        <torusGeometry args={[RADIUS + 0.02, dark ? 0.014 : 0.009, 8, 96]} />
        <meshBasicMaterial ref={ringMat} color={dark ? "#f0ede4" : "#3a3c40"} transparent opacity={dark ? 0.92 : 0.45} />
      </mesh>
      <mesh rotation={[-Math.PI / 2, 0, 0]}>
        <circleGeometry args={[RADIUS + 0.02, 64]} />
        <meshBasicMaterial color={dark ? "#f0ede4" : "#3a3c40"} transparent opacity={0.03} side={THREE.DoubleSide} depthWrite={false} />
      </mesh>
      {dark && <pointLight color="#d08a3e" intensity={12} distance={6.5} decay={2} />}
    </group>
  )
}

function Specimen({ dark, focused, focusMarker, onFocusMarker }: {
  dark: boolean
  focused: boolean
  focusMarker: number | null
  onFocusMarker: (i: number) => void
}) {
  const outer = useRef<THREE.Mesh>(null)
  const inner = useRef<THREE.Mesh>(null)
  useFrame(({ clock }, delta) => {
    const t = clock.elapsedTime
    if (outer.current) {
      outer.current.rotation.y += delta * 0.12
      outer.current.rotation.x = Math.sin(t * 0.3) * 0.06
      outer.current.position.y = Math.sin(t * 0.55) * 0.08
    }
    if (inner.current) {
      inner.current.rotation.y -= delta * 0.08
      inner.current.position.y = outer.current?.position.y ?? 0
    }
  })
  const wire = dark ? "#cfc9ba" : "#3a3c40"
  return (
    <group>
      <mesh ref={outer}>
        <icosahedronGeometry args={[1.02, 1]} />
        <meshBasicMaterial color={wire} wireframe transparent opacity={dark ? 0.3 : 0.4} />
      </mesh>
      <mesh ref={inner} scale={0.86}>
        <icosahedronGeometry args={[1.02, 3]} />
        <MeshDistortMaterial
          color={dark ? "#0f3d33" : "#cfe8da"}
          emissive={dark ? "#2ce6b8" : "#0e6b52"}
          emissiveIntensity={focused ? 0.75 : dark ? 0.4 : 0.34}
          distort={0.32}
          speed={0.9}
          roughness={0.3}
          metalness={0.06}
          transparent
          opacity={dark ? 0.92 : 0.58}
        />
      </mesh>
      {MARKERS.map((m, i) => (
        <group key={m.label} position={m.pos}>
          <mesh
            onClick={(e) => {
              e.stopPropagation()
              onFocusMarker(i)
              window.dispatchEvent(new CustomEvent("vl-organ", { detail: m.label }))
            }}
          >
            <sphereGeometry args={[0.06, 16, 16]} />
            <meshBasicMaterial color={m.color} />
          </mesh>
          {/* generous invisible hit target — the visible dot is only ~10px */}
          <mesh
            onClick={(e) => {
              e.stopPropagation()
              onFocusMarker(i)
              window.dispatchEvent(new CustomEvent("vl-organ", { detail: m.label }))
            }}
          >
            <sphereGeometry args={[0.22, 8, 8]} />
            <meshBasicMaterial visible={false} />
          </mesh>
          <Html center distanceFactor={9} style={{ pointerEvents: "none" }}>
            <span className={`scene-tag ${focused && focusMarker === i ? "pop" : ""}`} style={{ color: dark ? undefined : "#3a3c40" }}>{m.label}</span>
          </Html>
        </group>
      ))}
    </group>
  )
}


type Shard = { label: string; query: string; radiusX: number; radiusZ: number; speed: number; phase: number; y: number }
// right-biased elliptical orbit: shards never pass behind the hero card
const SHARDS: Shard[] = [
  { label: "NUTRITION", query: "nutrition diet vitamins", radiusX: 1.05, radiusZ: 2.4, speed: 0.32, phase: 0.4, y: 1.5 },
  { label: "SLEEP", query: "sleep hygiene insomnia", radiusX: 1.3, radiusZ: 2.7, speed: 0.26, phase: 2.2, y: -1.5 },
  { label: "HYDRATION", query: "dehydration oral rehydration", radiusX: 1.55, radiusZ: 3.0, speed: 0.22, phase: 4.1, y: 0.1 },
]

function KnowledgeShards({ dark }: { dark: boolean }) {
  const group = useRef<THREE.Group>(null)
  const [hovered, setHovered] = useState<number | null>(null)
  useFrame(({ clock }, delta) => {
    const g = group.current
    if (!g) return
    const t = clock.elapsedTime
    g.children.forEach((child, i) => {
      const sh = SHARDS[i]
      if (!sh) return
      const a = t * sh.speed + sh.phase
      child.position.set(1.45 + Math.cos(a) * sh.radiusX, sh.y + Math.sin(t * 0.7 + sh.phase) * 0.15, Math.sin(a) * sh.radiusZ)
      child.rotation.y += delta * (hovered === i ? 2.2 : 0.9)
      child.rotation.x += delta * 0.35
      const target = hovered === i ? 1.5 : 1
      child.scale.setScalar(child.scale.x + (target - child.scale.x) * 0.12)
    })
  })
  const col = dark ? "#2ce6b8" : "#0e6b52"
  return (
    <group ref={group}>
      {SHARDS.map((sh, i) => (
        <group key={sh.label}>
          <mesh
            onClick={(e) => {
              e.stopPropagation()
              window.dispatchEvent(new CustomEvent("vl-organ", { detail: sh.label }))
            }}
            onPointerOver={(e) => { e.stopPropagation(); setHovered(i); document.body.style.cursor = "pointer" }}
            onPointerOut={() => { setHovered(null); document.body.style.cursor = "auto" }}
          >
            <octahedronGeometry args={[0.14, 0]} />
            <meshStandardMaterial
              color={dark ? "#0d241d" : "#dcefe4"}
              emissive={col}
              emissiveIntensity={hovered === i ? 2.2 : 1.1}
              flatShading
            />
          </mesh>
          {hovered === i && (
            <Html center distanceFactor={10} style={{ pointerEvents: "none" }}>
              <span className="scene-tag" style={{ color: dark ? undefined : "#3a3c40" }}>{sh.label}</span>
            </Html>
          )}
        </group>
      ))}
    </group>
  )
}


/* OuterRing — a second, thinner gantry ring on a tilted axis, counter-rotating:
   depth and instrument complexity without clutter. */
function OuterRing({ dark }: { dark: boolean }) {
  const ring = useRef<THREE.Mesh>(null)
  useFrame(({ clock }) => {
    const m = ring.current
    if (!m) return
    m.rotation.z = clock.elapsedTime * 0.18
  })
  return (
    <mesh ref={ring} rotation={[Math.PI / 2.6, 0, 0]}>
      <torusGeometry args={[RADIUS + 0.55, 0.004, 6, 96]} />
      <meshBasicMaterial color={dark ? "#2ce6b8" : "#0e6b52"} transparent opacity={dark ? 0.3 : 0.35} />
    </mesh>
  )
}

/* RoiPulse — a small torus around the amber flag that breathes; draws the eye
   to the one warm signal even when the sweep ring is elsewhere. */
function RoiPulse({ dark, roiY }: { dark: boolean; roiY: number }) {
  const t = useRef<THREE.Mesh>(null)
  useFrame(({ clock }) => {
    const m = t.current
    if (!m) return
    const k = 1 + Math.sin(clock.elapsedTime * 2.4) * 0.35
    m.scale.setScalar(k)
  })
  return (
    <mesh ref={t} position={[0.72, roiY, 0.34]} rotation={[Math.PI / 2.4, 0.4, 0]}>
      <torusGeometry args={[0.16, 0.006, 6, 48]} />
      <meshBasicMaterial color="#d08a3e" transparent opacity={dark ? 0.7 : 0.55} />
    </mesh>
  )
}

/* DataMotes — tiny teal particles rising through the volume: the garden's
   life circulating inside the scan, and motion that reads at a glance. */
function DataMotes({ dark }: { dark: boolean }) {
  const pts = useRef<THREE.Points>(null)
  const positions = useMemo(() => {
    const arr = new Float32Array(80 * 3)
    for (let i = 0; i < 80; i++) {
      const r = Math.sqrt(Math.random()) * (RADIUS - 0.2)
      const a = Math.random() * Math.PI * 2
      arr[i * 3] = Math.cos(a) * r
      arr[i * 3 + 1] = (Math.random() - 0.5) * (HEIGHT - 0.3)
      arr[i * 3 + 2] = Math.sin(a) * r
    }
    return arr
  }, [])
  useFrame((_, delta) => {
    const p = pts.current
    if (!p) return
    const pos = p.geometry.attributes.position as THREE.BufferAttribute
    for (let i = 0; i < 80; i++) {
      let y = pos.getY(i) + delta * (0.12 + (i % 5) * 0.05)
      if (y > HEIGHT / 2) y = -HEIGHT / 2
      pos.setY(i, y)
    }
    pos.needsUpdate = true
  })
  return (
    <points ref={pts}>
      <bufferGeometry>
        <bufferAttribute attach="attributes-position" args={[positions, 3]} />
      </bufferGeometry>
      <pointsMaterial size={2.4} sizeAttenuation={false} color={dark ? "#2ce6b8" : "#0e6b52"}
        transparent opacity={0.55} blending={THREE.AdditiveBlending} depthWrite={false} />
    </points>
  )
}

function Volume() {
  const group = useRef<THREE.Group>(null)
  const cloud = useRef<THREE.Points>(null)
  const input = useSceneInput()
  const dark = useDarkScene()
  const [focused, setFocused] = useState(false)
  const [focusMarker, setFocusMarker] = useState<number | null>(null)
  const focusMarkerRef = useRef<number | null>(null)
  const focusUntil = useRef(0)
  const roiY = 0.42

  const positions = useMemo(() => {
    const arr = new Float32Array(900 * 3)
    for (let i = 0; i < 900; i++) {
      const r = Math.sqrt(Math.random()) * (RADIUS - 0.14)
      const a = Math.random() * Math.PI * 2
      arr[i * 3] = Math.cos(a) * r
      arr[i * 3 + 1] = (Math.random() - 0.5) * (HEIGHT - 0.25)
      arr[i * 3 + 2] = Math.sin(a) * r
    }
    return arr
  }, [])

  // atlas rail: focus a specific organ from the UI (component body — hooks
  // must never live inside the useFrame animation callback)
  useEffect(() => {
    const onFocus = (e: Event) => {
      const label = String((e as CustomEvent).detail || "")
      const i = MARKERS.findIndex((m) => m.label === label)
      if (i >= 0) {
        focusMarkerRef.current = i
        focusUntil.current = performance.now() + 3500
      }
    }
    window.addEventListener("vl-focus-organ", onFocus)
    return () => window.removeEventListener("vl-focus-organ", onFocus)
  }, [])

  useFrame(({ camera, clock }, delta) => {
    const g = group.current
    if (!g) return
    const t = clock.elapsedTime
    g.rotation.y = THREE.MathUtils.damp(
      g.rotation.y, t * 0.06 + input.scroll * Math.PI * 1.5 + input.mouse.x * 0.08 + input.drag, 3, delta,
    )
    g.rotation.x = THREE.MathUtils.damp(g.rotation.x, input.mouse.y * 0.04, 3, delta)
    if (cloud.current) cloud.current.rotation.y = -t * 0.05

    // click-to-focus: dolly toward the ROI / an organ marker, then release.
    // The volume stays centered on screen; the hero card overlaps only its edge.
    const wantFocus = performance.now() < focusUntil.current
    if (wantFocus !== focused) setFocused(wantFocus)
    const targetZ = wantFocus ? 4.4 : 7.3 + input.scroll * 1.8
    const mi = wantFocus ? focusMarkerRef.current : null
    const lookX = wantFocus && mi !== null ? MARKERS[mi].pos[0] : wantFocus ? 0.72 : 0
    const lookY = wantFocus && mi !== null ? MARKERS[mi].pos[1] : wantFocus ? roiY : 0.1
    camera.position.x = THREE.MathUtils.damp(camera.position.x, 0, 2.4, delta)
    camera.position.z = THREE.MathUtils.damp(camera.position.z, targetZ, 2.4, delta)
    camera.lookAt(lookX, lookY, 0)
  })

  const gridColors: [string, string] = dark ? ["#2a2c2e", "#1a1c1e"] : ["#d3cfc4", "#e2dfd6"]
  const focus = (ms: number, marker: number | null = null) => {
    focusUntil.current = performance.now() + ms
    setFocusMarker(marker)
    focusMarkerRef.current = marker
  }

  return (
    <>
      <group ref={group}>
        <Instances limit={SLICES} range={SLICES}>
          <torusGeometry args={[RADIUS, 0.0028, 6, 72]} />
          <meshBasicMaterial color={dark ? "#cfc9ba" : "#26282c"} transparent opacity={dark ? 0.14 : 0.3} />
          {Array.from({ length: SLICES }, (_, i) => {
            const y = -HEIGHT / 2 + (i / (SLICES - 1)) * HEIGHT
            return <Instance key={i} position={[0, y, 0]} rotation={[-Math.PI / 2, 0, 0]} scale={i % 7 === 0 ? 1.004 : 1} />
          })}
        </Instances>
        <points ref={cloud}>
          <bufferGeometry>
            <bufferAttribute attach="attributes-position" args={[positions, 3]} />
          </bufferGeometry>
          <pointsMaterial
            size={0.02}
            color={dark ? "#a49f92" : "#43464c"}
            transparent
            opacity={0.5}
            blending={THREE.AdditiveBlending}
            depthWrite={false}
          />
        </points>
        <Specimen dark={dark} focused={focused} focusMarker={focusMarker} onFocusMarker={(i) => focus(2800, i)} />
        <ScanRing dark={dark} roiY={roiY} />
        <OuterRing dark={dark} />
        <RoiPulse dark={dark} roiY={roiY} />
        <DataMotes dark={dark} />
        {/* region of interest — the one warm signal; click to focus */}
        <mesh
          position={[0.72, roiY, 0.34]}
          onClick={(e) => {
            e.stopPropagation()
            focus(2800)
          }}
        >
          <sphereGeometry args={[0.09, 24, 24]} />
          <meshStandardMaterial color="#3a2410" emissive="#d08a3e" emissiveIntensity={focused ? 2.4 : 1.5} />
        </mesh>
        <Html position={[0.72, roiY + 0.3, 0.34]} center distanceFactor={10} style={{ pointerEvents: "none" }}>
          <span className={`scene-tag warn ${focused && focusMarker === null ? "pop" : ""}`}>ROI · 0.8 CM · REVIEW</span>
        </Html>
        <gridHelper args={[12, 24, gridColors[0], gridColors[1]]} position={[0, -HEIGHT / 2 - 0.35, 0]} />
        <KnowledgeShards dark={dark} />
      </group>
      {/* bioluminescent spores — the garden living inside the scan */}
      <Sparkles count={90} scale={[7, 4.5, 7]} size={2} speed={0.25} color="#2ce6b8" opacity={dark ? 0.5 : 0.28} />
      <Sparkles count={30} scale={[5, 3.4, 5]} size={2.4} speed={0.18} color="#d08a3e" opacity={dark ? 0.35 : 0.2} />
      <Dust dark={dark} />
      <EffectComposer>
        <Bloom intensity={dark ? 0.55 : 0.18} luminanceThreshold={dark ? 0.3 : 0.62} luminanceSmoothing={0.3} mipmapBlur />
      </EffectComposer>
    </>
  )
}

export default function DeepScanScene() {
  return (
    <Canvas
      dpr={[1, 1.75]}
      camera={{ position: [0, 0.6, 6.6], fov: 42 }}
      gl={{ antialias: true, alpha: true, powerPreference: "high-performance" }}
      style={{ position: "absolute", inset: 0 }}
    >
      <ambientLight intensity={0.42} />
      <Volume />
    </Canvas>
  )
}
