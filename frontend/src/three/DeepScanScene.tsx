import { useMemo, useRef, useState } from "react"
import { Canvas, useFrame } from "@react-three/fiber"
import { Html, Instance, Instances } from "@react-three/drei"
import { Bloom, EffectComposer } from "@react-three/postprocessing"
import * as THREE from "three"
import { sweepStore, useDarkScene, useSceneInput } from "./SceneCanvas"

/* DEEP SCAN — what you are looking at:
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
  { label: "HEART", pos: [0.52, 0.55, 0.42], color: "#e07a5f" },
  { label: "LUNGS", pos: [-0.62, 0.78, -0.2], color: "#8fbc98" },
  { label: "LIVER", pos: [0.48, -0.42, -0.5], color: "#d08a3e" },
  { label: "BRAIN", pos: [-0.1, 1.28, 0.25], color: "#d9c9a8" },
]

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
        <torusGeometry args={[RADIUS + 0.02, 0.014, 8, 96]} />
        <meshBasicMaterial ref={ringMat} color={dark ? "#f0ede4" : "#1b1c1e"} transparent opacity={0.92} />
      </mesh>
      <mesh rotation={[-Math.PI / 2, 0, 0]}>
        <circleGeometry args={[RADIUS + 0.02, 64]} />
        <meshBasicMaterial color={dark ? "#f0ede4" : "#1b1c1e"} transparent opacity={0.04} side={THREE.DoubleSide} depthWrite={false} />
      </mesh>
      {dark && <pointLight color="#d08a3e" intensity={12} distance={6.5} decay={2} />}
    </group>
  )
}

function Specimen({ dark, focused }: { dark: boolean; focused: boolean }) {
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
        <icosahedronGeometry args={[1.02, 1]} />
        <meshStandardMaterial
          color={dark ? "#131a17" : "#e9e6dd"}
          emissive={dark ? "#2ce6b8" : "#0e6b52"}
          emissiveIntensity={focused ? 0.6 : dark ? 0.16 : 0.22}
          flatShading
          roughness={0.5}
          transparent
          opacity={0.85}
        />
      </mesh>
      {MARKERS.map((m) => (
        <group key={m.label} position={m.pos}>
          <mesh>
            <sphereGeometry args={[0.045, 16, 16]} />
            <meshBasicMaterial color={m.color} />
          </mesh>
          <Html center distanceFactor={9} style={{ pointerEvents: "none" }}>
            <span className="scene-tag" style={{ color: dark ? undefined : "#3a3c40" }}>{m.label}</span>
          </Html>
        </group>
      ))}
    </group>
  )
}

function Volume() {
  const group = useRef<THREE.Group>(null)
  const cloud = useRef<THREE.Points>(null)
  const input = useSceneInput()
  const dark = useDarkScene()
  const [focused, setFocused] = useState(false)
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

  useFrame(({ camera, clock }, delta) => {
    const g = group.current
    if (!g) return
    const t = clock.elapsedTime
    g.rotation.y = THREE.MathUtils.damp(
      g.rotation.y, t * 0.06 + input.scroll * Math.PI * 0.9 + input.mouse.x * 0.08 + input.drag, 3, delta,
    )
    g.rotation.x = THREE.MathUtils.damp(g.rotation.x, input.mouse.y * 0.04, 3, delta)
    if (cloud.current) cloud.current.rotation.y = -t * 0.05

    // click-to-focus: dolly toward the ROI for a moment, then release.
    // Camera sits left of center so the volume reads right-of-center (Astraea-style)
    const wantFocus = performance.now() < focusUntil.current
    if (wantFocus !== focused) setFocused(wantFocus)
    const targetX = wantFocus ? -0.6 : -2.1
    const targetZ = wantFocus ? 4.6 : 6.6
    camera.position.x = THREE.MathUtils.damp(camera.position.x, targetX, 2.4, delta)
    camera.position.z = THREE.MathUtils.damp(camera.position.z, targetZ, 2.4, delta)
    camera.lookAt(wantFocus ? 0.9 : 0.9, wantFocus ? roiY : 0.1, 0)
  })

  const gridColors: [string, string] = dark ? ["#2a2c2e", "#1a1c1e"] : ["#d3cfc4", "#e2dfd6"]

  return (
    <>
      <group ref={group}>
        <Instances limit={SLICES} range={SLICES}>
          <torusGeometry args={[RADIUS, 0.0028, 6, 72]} />
          <meshBasicMaterial color={dark ? "#cfc9ba" : "#26282c"} transparent opacity={dark ? 0.14 : 0.2} />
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
        <Specimen dark={dark} focused={focused} />
        <ScanRing dark={dark} roiY={roiY} />
        {/* region of interest — the one warm signal; click to focus */}
        <mesh
          position={[0.72, roiY, 0.34]}
          onClick={(e) => {
            e.stopPropagation()
            focusUntil.current = performance.now() + 2800
          }}
        >
          <sphereGeometry args={[0.09, 24, 24]} />
          <meshStandardMaterial color="#3a2410" emissive="#d08a3e" emissiveIntensity={focused ? 2.4 : 1.5} />
        </mesh>
        <Html position={[0.72, roiY + 0.3, 0.34]} center distanceFactor={10} style={{ pointerEvents: "none" }}>
          <span className={`scene-tag warn ${focused ? "pop" : ""}`}>ROI · 0.8 CM · REVIEW</span>
        </Html>
        <gridHelper args={[12, 24, gridColors[0], gridColors[1]]} position={[0, -HEIGHT / 2 - 0.35, 0]} />
      </group>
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
