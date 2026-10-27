import { useEffect, useMemo, useRef, useState } from "react"
import { Canvas, useFrame } from "@react-three/fiber"
import { Html, Sparkles } from "@react-three/drei"
import { Bloom, EffectComposer, Vignette } from "@react-three/postprocessing"
import * as THREE from "three"
import { useDarkScene, useSceneInput } from "./SceneCanvas"

/* BLUEPRINT WEAVE — the planet knits the blueprints.
   A luminous planet is wrapped, thread by thread, in woven arcs while a
   shuttle pulls glowing threads outward to a floating blueprint sheet —
   where the schematic of the human machine is drawn, then morphs:
   heart → lungs → brain. The blueprint itself changes shape. */

const BPM = 72

type Marker = { label: string; pos: [number, number, number]; color: string }
const MARKERS: Marker[] = [
  { label: "HEART", pos: [1.15, 1.35, 0.4], color: "#f5a45c" },
  { label: "LUNGS", pos: [3.2, 1.9, -0.5], color: "#e86a4a" },
  { label: "BRAIN", pos: [4.4, 2.6, 0.5], color: "#f8bd85" },
]

/* ---------------- the planet + its woven arcs ---------------- */
function Planet({ dark, weaveT }: { dark: boolean; weaveT: number }) {
  const group = useRef<THREE.Group>(null)
  const shuttle = useRef<THREE.Mesh>(null)
  const shuttleArc = useRef(0)

  // 9 weaving arcs: great circles at varied tilts
  const arcs = useMemo(
    () =>
      Array.from({ length: 9 }, (_, i) => {
        const tilt = (i / 9) * Math.PI
        const yaw = i * 0.7
        return { tilt, yaw, radius: 1.42 + (i % 3) * 0.015 }
      }),
    [],
  )

  useFrame(({ clock }) => {
    const g = group.current
    if (!g) return
    const t = clock.elapsedTime
    g.rotation.y = t * 0.08
    // the shuttle circles the planet, "laying" each thread
    shuttleArc.current = Math.floor((t * 0.5) % arcs.length)
    const arcT = (t * 0.5) % 1
    const arc = arcs[shuttleArc.current]
    if (shuttle.current) {
      const a = arcT * Math.PI * 2
      const v = new THREE.Vector3(Math.cos(a) * arc.radius, 0, Math.sin(a) * arc.radius)
      v.applyEuler(new THREE.Euler(arc.tilt, arc.yaw, 0))
      shuttle.current.position.copy(v)
    }
    // arc visibility follows the weave progress: threads appear then hold
    g.children.forEach((child, i) => {
      const arcIdx = i - 1 // children: [0 = shuttle, 1.. = arcs]
      if (arcIdx < 0) return
      const show = weaveT * arcs.length > arcIdx
      child.visible = show
    })
  })

  const threadColor = dark ? "#f5a45c" : "#b06f26"
  return (
    <group ref={group}>
      {/* the planet */}
      <mesh>
        <sphereGeometry args={[1.28, 48, 48]} />
        <meshStandardMaterial
          color={dark ? "#1c0e07" : "#e8dcc8"}
          emissive={dark ? "#f5a45c" : "#b06f26"}
          emissiveIntensity={dark ? 0.32 : 0.22}
          roughness={0.5}
          transparent
          opacity={0.95}
        />
      </mesh>
      {/* the shuttle: a bright thread-laying dot */}
      <mesh ref={shuttle}>
        <sphereGeometry args={[0.05, 12, 12]} />
        <meshBasicMaterial color="#f5a45c" />
      </mesh>
      {/* woven arcs */}
      {arcs.map((a, i) => (
        <mesh key={i} rotation={[a.tilt, a.yaw, 0]}>
          <torusGeometry args={[a.radius, 0.006, 6, 128]} />
          <meshBasicMaterial color={threadColor} transparent opacity={dark ? 0.5 : 0.4} blending={THREE.AdditiveBlending} depthWrite={false} />
        </mesh>
      ))}
    </group>
  )
}

/* ---------------- blueprint shape samplers (N ordered points each) ---------------- */
const N_PTS = 160

function heartShape(scale: number): [number, number][] {
  const pts: [number, number][] = []
  for (let i = 0; i <= N_PTS; i++) {
    const t = (i / N_PTS) * Math.PI * 2
    const x = 16 * Math.pow(Math.sin(t), 3)
    const y = 13 * Math.cos(t) - 5 * Math.cos(2 * t) - 2 * Math.cos(3 * t) - Math.cos(4 * t)
    pts.push([x * scale, y * scale])
  }
  return pts
}

function lungsShape(scale: number): [number, number][] {
  const pts: [number, number][] = []
  const half = (mirror: number, start: number, end: number) => {
    for (let i = start; i < end; i++) {
      const t = (i / N_PTS) * Math.PI
      // a lobe: rounded dome with a flat inner edge
      const x = mirror * (Math.sin(t) * 0.9 + 0.18)
      const y = Math.cos(t) * 1.1 - 0.1
      pts.push([x * scale, y * scale])
    }
  }
  half(1, 0, N_PTS / 2)
  half(-1, N_PTS / 2, N_PTS)
  pts.push(pts[pts.length - 1]) // pad to N_PTS + 1 so the vertex builder never reads past the end
  return pts
}

function brainShape(scale: number): [number, number][] {
  const pts: [number, number][] = []
  for (let i = 0; i <= N_PTS; i++) {
    const t = (i / N_PTS) * Math.PI * 2
    // skull dome + squiggly cortex folds along the bottom
    const r = 1 + 0.08 * Math.sin(t * 7)
    const x = Math.cos(t) * r
    const y = Math.max(Math.sin(t) * r, -0.25 + 0.12 * Math.sin(t * 11))
    pts.push([x * scale, y * scale])
  }
  return pts
}

const SHAPES = [
  { key: "CARDIAC · v1", pts: heartShape(0.42) },
  { key: "PULMONARY · v2", pts: lungsShape(0.5) },
  { key: "NEURAL · v3", pts: brainShape(0.55) },
]

/* the morphing schematic: drawn on, then morphed to the next blueprint */
function BlueprintSchematic({ dark, origin }: { dark: boolean; origin: [number, number, number] }) {
  const linesRef = useRef<THREE.LineSegments>(null)
  const labelRef = useRef<HTMLSpanElement>(null)
  const state = useRef({ shape: 0, draw: 0, hold: 0, morph: 0 })

  // precompute segment vertex arrays for every shape (N_PTS segments → 2 verts each)
  const shapeVerts = useMemo(() => {
    return SHAPES.map((sh) => {
      const arr = new Float32Array(N_PTS * 2 * 3)
      for (let i = 0; i < N_PTS; i++) {
        const [x1, y1] = sh.pts[i]
        const [x2, y2] = sh.pts[i + 1]
        arr[i * 6] = x1
        arr[i * 6 + 1] = y1
        arr[i * 6 + 2] = 0
        arr[i * 6 + 3] = x2
        arr[i * 6 + 4] = y2
        arr[i * 6 + 5] = 0
      }
      return arr
    })
  }, [])

  const draw = useMemo(() => new Float32Array(N_PTS * 2 * 3), [])

  useEffect(() => {
    const geo = linesRef.current?.geometry
    if (geo) geo.setAttribute("position", new THREE.BufferAttribute(draw, 3))
  }, [draw])

  useFrame((_, delta) => {
    const geo = linesRef.current?.geometry
    if (!geo) return
    const st = state.current
    const next = (st.shape + 1) % SHAPES.length
    const dt = Math.min(delta, 0.05)

    if (st.draw < 1) {
      st.draw = Math.min(1, st.draw + dt * 0.55) // draw-on phase
    } else if (st.hold < 1.6) {
      st.hold += dt // hold phase
    } else {
      st.morph = (st.morph ?? 0) + dt * 0.5 // morph phase
      if (st.morph >= 1) {
        st.shape = next
        st.morph = 0
        st.draw = 0
        st.hold = 0
      }
    }

    const A = shapeVerts[st.shape]
    const B = shapeVerts[next]
    const k = st.morph ?? 0
    const e = k < 1 ? k * k * (3 - 2 * k) : 1 // smoothstep

    for (let i = 0; i < A.length; i++) {
      draw[i] = A[i] + (B[i] - A[i]) * e
    }
    ;(geo.attributes.position as THREE.BufferAttribute).needsUpdate = true
    geo.setDrawRange(0, Math.floor(N_PTS * Math.min(1, st.draw)) * 2)

    if (labelRef.current) {
      const label = k > 0.5 ? SHAPES[next].key : SHAPES[st.shape].key
      if (labelRef.current.textContent !== label) labelRef.current.textContent = label
    }
  })

  const col = dark ? "#f5a45c" : "#8f5316"
  return (
    <group position={origin} rotation={[0, -0.35, 0]}>
      {/* blueprint paper: dark sheet + fine grid */}
      <mesh>
        <planeGeometry args={[3.1, 3.4]} />
        <meshStandardMaterial color={dark ? "#0d0806" : "#f7f0e6"} roughness={0.9} transparent opacity={dark ? 0.82 : 0.94} />
      </mesh>
      <gridHelper args={[3.1, 16, dark ? "#3a2010" : "#d8c8a8", dark ? "#241209" : "#e6dac2"]} position={[0, 0, 0.01]} />
      {/* the schematic, drawn then morphed */}
      <lineSegments ref={linesRef} position={[0, 0, 0.06]}>
        <bufferGeometry>
          <bufferAttribute attach="attributes-position" args={[draw, 3]} />
        </bufferGeometry>
        <lineBasicMaterial color={col} transparent opacity={0.95} blending={THREE.AdditiveBlending} depthWrite={false} />
      </lineSegments>
      <Html position={[0, -1.45, 0.06]} center distanceFactor={9} style={{ pointerEvents: "none" }}>
        <span ref={labelRef} className="scene-tag warn">{SHAPES[0].key}</span>
      </Html>
      <Html position={[0, 1.55, 0.06]} center distanceFactor={9} style={{ pointerEvents: "none" }}>
        <span className="scene-tag" style={{ color: dark ? undefined : "#3a3c40" }}>BLUEPRINT · ANIMA</span>
      </Html>
    </group>
  )
}

/* ---------------- threads from the planet to the blueprint ---------------- */
function Threads({ dark, origin }: { dark: boolean; origin: [number, number, number] }) {
  const group = useRef<THREE.Group>(null)
  const mats = useRef<THREE.LineDashedMaterial[]>([])
  const lines = useMemo(() => {
    const corners: [number, number][] = [[-1.4, 1.5], [1.4, 1.5], [-1.4, -1.4], [1.4, -1.4]]
    return corners.map(([cx, cy], i) => {
      const a = (i / 4) * Math.PI * 2 + 0.6
      const curve = new THREE.CatmullRomCurve3([
        new THREE.Vector3(Math.cos(a) * 1.45, Math.sin(a * 2) * 0.5, Math.sin(a) * 1.45),
        new THREE.Vector3((Math.cos(a) * 1.45 + origin[0] + cx) / 2 + Math.cos(a) * 0.6,
          (Math.sin(a * 2) * 0.5 + origin[1] + cy) / 2 + 0.5 + i * 0.2,
          (Math.sin(a) * 1.45 + origin[2]) / 2),
        new THREE.Vector3(origin[0] + cx * 0.92, origin[1] + cy * 0.92, origin[2] + 0.05),
      ])
      const geo = new THREE.BufferGeometry().setFromPoints(curve.getPoints(60))
      const mat = new THREE.LineDashedMaterial({
        color: dark ? "#f5a45c" : "#8f5316",
        transparent: true,
        opacity: dark ? 0.6 : 0.45,
        dashSize: 0.16,
        gapSize: 0.1,
      })
      const line = new THREE.Line(geo, mat)
      line.computeLineDistances()
      mats.current[i] = mat
      return line
    })
  }, [dark, origin])
  useFrame(({ clock }) => {
    mats.current.forEach((m, i) => {
      if (m) m.scale = 1 + ((clock.elapsedTime * (0.6 + i * 0.1)) % 1) * 2
    })
  })
  return <group ref={group}>{lines.map((line, i) => <primitive key={i} object={line} />)}</group>
}

function BlueprintWeave() {
  const input = useSceneInput()
  const dark = useDarkScene()
  const [panel, setPanel] = useState<string | null>(null)
  const zoomRef = useRef(0)

  useEffect(() => {
    const onZoom = (e: Event) => {
      const mod = String((e as CustomEvent).detail || "")
      zoomRef.current = mod === "ascula" ? 1 : 0
    }
    window.addEventListener("vl-zoom-module", onZoom)
    return () => window.removeEventListener("vl-zoom-module", onZoom)
  }, [])

  const origin: [number, number, number] = [3.1, 0.3, -0.4]

  useFrame(({ camera, clock }, delta) => {
    const t = clock.elapsedTime
    // the weave progress loops: threads appear one by one, hold, re-weave
    void t
    const targetZ = zoomRef.current ? 3.4 : 8.4 + input.scroll * 1.4
    const targetX = (zoomRef.current ? 1.2 : 0) + input.mouse.x * 0.35
    const targetY = 0.3 + input.mouse.y * -0.3 + Math.sin(t * 0.35) * 0.14
    camera.position.x = THREE.MathUtils.damp(camera.position.x, targetX, 2, delta)
    camera.position.y = THREE.MathUtils.damp(camera.position.y, targetY, 2, delta)
    camera.position.z = THREE.MathUtils.damp(camera.position.z, targetZ, 2, delta)
    camera.lookAt(zoomRef.current ? 2.2 : 1.2, 0.3, 0)
  })

  void panel
  void setPanel
  return (
    <>
      <ambientLight intensity={dark ? 0.3 : 0.6} />
      <directionalLight position={[5, 6, 5]} intensity={dark ? 0.3 : 0.6} color="#ffd9b0" />
      <Planet dark={dark} weaveT={1} />
      <BlueprintSchematic dark={dark} origin={origin} />
      <Threads dark={dark} origin={origin} />
      {MARKERS.map((m, i) => (
        <Html key={i} position={m.pos} center distanceFactor={11} style={{ pointerEvents: "none" }}>
          <span className="scene-tag" style={{ color: dark ? undefined : "#3a3c40" }}>{m.label}</span>
        </Html>
      ))}
      <Sparkles count={90} scale={[12, 7, 10]} size={2} speed={0.2} color="#f5a45c" opacity={dark ? 0.45 : 0.28} />
      <EffectComposer>
        <Bloom intensity={dark ? 0.9 : 0.3} luminanceThreshold={dark ? 0.22 : 0.55} luminanceSmoothing={0.3} mipmapBlur />
        <Vignette eskil={false} offset={0.2} darkness={dark ? 0.8 : 0.35} />
      </EffectComposer>
    </>
  )
}

export default function BlueprintWeaveScene() {
  return (
    <Canvas
      dpr={[1, 1.75]}
      camera={{ position: [0, 0.3, 8.4], fov: 46 }}
      gl={{ antialias: true, alpha: true, powerPreference: "high-performance" }}
      style={{ position: "absolute", inset: 0 }}
    >
      <BlueprintWeave />
    </Canvas>
  )
}
