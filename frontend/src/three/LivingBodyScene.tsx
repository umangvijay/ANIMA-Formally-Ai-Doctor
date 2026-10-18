import { useEffect, useMemo, useRef } from "react"
import { Canvas, useFrame } from "@react-three/fiber"
import { Html, MeshDistortMaterial, Sparkles } from "@react-three/drei"
import { Bloom, EffectComposer, Vignette } from "@react-three/postprocessing"
import * as THREE from "three"
import { sweepStore, useDarkScene, useSceneInput } from "./SceneCanvas"

/* ANIMA — The Living Body.
   The camera floats INSIDE a luminous anatomical universe: a huge softly
   beating translucent heart glows at center like a sun, neuron filaments
   branch like lightning trees toward the horizon, red-gold blood cells drift
   like bokeh, and thin rivers of light pulse along capillary vessels.
   Clicking ASCULA in the dock (vl-zoom-module) dives the camera into the
   heart. Everything is procedural — no model downloads. */

const BPM = 72

type Marker = { label: string; pos: [number, number, number]; color: string }
const MARKERS: Marker[] = [
  { label: "HEART", pos: [0.62, 0.5, 0.55], color: "#f5a45c" },
  { label: "LUNGS", pos: [-0.95, 0.95, -0.3], color: "#e86a4a" },
  { label: "BRAIN", pos: [-0.15, 2.15, 0.3], color: "#f8bd85" },
  { label: "LIVER", pos: [0.7, -0.9, -0.6], color: "#e08a3e" },
]

/* ---------------- the heart-sun ---------------- */
function Heart({ dark }: { dark: boolean }) {
  const main = useRef<THREE.Mesh>(null)
  const secondary = useRef<THREE.Mesh>(null)
  useFrame(({ clock }) => {
    const t = clock.elapsedTime
    // two-bump cardiac waveform at BPM, scaled by the motion control
    const beat = Math.pow(Math.max(0, Math.sin(t * BPM * 0.0166667 * Math.PI * 2 * sweepStore.get())), 8)
    const s = 1 + 0.045 * beat
    if (main.current) {
      main.current.scale.set(1.25 * s, 1.12 * s, 1.1 * s)
      main.current.rotation.z = Math.sin(t * 0.22) * 0.05
    }
    if (secondary.current) {
      secondary.current.scale.setScalar((0.62 + 0.03 * beat) * (1 + 0.02 * Math.sin(t * 1.7)))
    }
  })
  const base = dark ? "#2a0f06" : "#f3ddc8"
  const emissive = dark ? "#f5a45c" : "#c77e32"
  return (
    <group position={[0, 0.1, 0]}>
      {/* left ventricle — the big lobe, tilted */}
      <mesh ref={main} rotation={[0, 0, -0.18]}>
        <sphereGeometry args={[1.42, 64, 64]} />
        <MeshDistortMaterial
          color={base}
          emissive={emissive}
          emissiveIntensity={dark ? 0.55 : 0.4}
          distort={0.22}
          speed={1.4}
          roughness={0.35}
          metalness={0.05}
          transparent
          opacity={0.9}
        />
      </mesh>
      {/* right lobe — smaller, upper-right overlap gives the cardiac silhouette */}
      <mesh ref={secondary} position={[0.72, 0.78, 0.15]} rotation={[0, 0, 0.35]}>
        <sphereGeometry args={[0.98, 48, 48]} />
        <MeshDistortMaterial
          color={base}
          emissive={emissive}
          emissiveIntensity={dark ? 0.5 : 0.36}
          distort={0.26}
          speed={1.2}
          roughness={0.35}
          transparent
          opacity={0.88}
        />
      </mesh>
      {/* apex — pulls the bottom into a point */}
      <mesh position={[0.15, -1.45, 0]} rotation={[Math.PI, 0, -0.12]}>
        <coneGeometry args={[0.85, 1.3, 40]} />
        <MeshDistortMaterial
          color={base}
          emissive={emissive}
          emissiveIntensity={dark ? 0.45 : 0.32}
          distort={0.2}
          speed={1.3}
          roughness={0.35}
          transparent
          opacity={0.9}
        />
      </mesh>
      <pointLight color="#f5a45c" intensity={dark ? 34 : 14} distance={22} decay={2} />
      {/* aortic arch */}
      <mesh position={[-0.35, 1.62, -0.05]} rotation={[0.2, 0, 0.5]}>
        <torusGeometry args={[0.5, 0.17, 16, 40, Math.PI * 1.15]} />
        <meshStandardMaterial color={dark ? "#4a1a0a" : "#e8c8a8"} emissive={emissive} emissiveIntensity={0.28} roughness={0.5} />
      </mesh>
      {/* pulmonary stubs */}
      <mesh position={[0.55, 1.5, 0.15]} rotation={[0, 0, -0.9]}>
        <cylinderGeometry args={[0.14, 0.18, 0.7, 16]} />
        <meshStandardMaterial color={dark ? "#4a1a0a" : "#e8c8a8"} emissive={emissive} emissiveIntensity={0.24} roughness={0.5} />
      </mesh>
      <mesh position={[-0.95, 1.28, 0.25]} rotation={[0, 0, 1.1]}>
        <cylinderGeometry args={[0.12, 0.16, 0.6, 16]} />
        <meshStandardMaterial color={dark ? "#4a1a0a" : "#e8c8a8"} emissive={emissive} emissiveIntensity={0.24} roughness={0.5} />
      </mesh>
      {/* surface veins — thin dark tubes hugging the myocardium */}
      <mesh position={[0.35, 0.2, 1.05]} rotation={[0.35, 0.2, 0.5]}>
        <torusGeometry args={[0.95, 0.028, 8, 48, Math.PI * 0.9]} />
        <meshStandardMaterial color={dark ? "#5e1c0c" : "#c98a5a"} emissive={emissive} emissiveIntensity={0.18} roughness={0.55} />
      </mesh>
      <mesh position={[-0.3, -0.1, 1.1]} rotation={[0.2, -0.3, -0.4]}>
        <torusGeometry args={[0.8, 0.024, 8, 48, Math.PI * 0.75]} />
        <meshStandardMaterial color={dark ? "#5e1c0c" : "#c98a5a"} emissive={emissive} emissiveIntensity={0.18} roughness={0.55} />
      </mesh>
    </group>
  )
}

/* ---------------- neuron filaments: branching lightning trees ---------------- */
function NeuronForest({ dark }: { dark: boolean }) {
  const matRef = useRef<THREE.LineBasicMaterial>(null)
  const positions = useMemo(() => {
    const pts: number[] = []
    const rand = (seed: number) => {
      const x = Math.sin(seed * 127.1 + 311.7) * 43758.5453
      return x - Math.floor(x)
    }
    let seed = 1
    for (let tree = 0; tree < 12; tree++) {
      const start = new THREE.Vector3((rand(seed++) - 0.5) * 2, (rand(seed++) - 0.5) * 2, (rand(seed++) - 0.5) * 2 - 1)
      let dir = start.clone().normalize()
      let p = dir.clone().multiplyScalar(1.8)
      for (let seg = 0; seg < 16; seg++) {
        const next = p.clone().add(dir.clone().multiplyScalar(0.5 + rand(seed++) * 0.5))
        next.x += (rand(seed++) - 0.5) * 0.5
        next.y += (rand(seed++) - 0.5) * 0.5
        next.z += (rand(seed++) - 0.5) * 0.5
        pts.push(p.x, p.y, p.z, next.x, next.y, next.z)
        p = next
        if (rand(seed++) > 0.72) {
          const bd = dir.clone().add(new THREE.Vector3(rand(seed++) - 0.5, rand(seed++) - 0.5, rand(seed++) - 0.5)).normalize()
          let bp = p.clone()
          for (let b = 0; b < 6; b++) {
            const bn = bp.clone().add(bd.clone().multiplyScalar(0.4 + rand(seed++) * 0.4))
            pts.push(bp.x, bp.y, bp.z, bn.x, bn.y, bn.z)
            bp = bn
          }
        }
        dir = next.clone().sub(p).normalize()
      }
    }
    return new Float32Array(pts)
  }, [])
  useFrame(({ clock }) => {
    if (matRef.current) {
      matRef.current.opacity = (dark ? 0.3 : 0.35) + Math.sin(clock.elapsedTime * 1.3) * 0.08
    }
  })
  return (
    <lineSegments>
      <bufferGeometry>
        <bufferAttribute attach="attributes-position" args={[positions, 3]} />
      </bufferGeometry>
      <lineBasicMaterial
        ref={matRef}
        color={dark ? "#f5a45c" : "#b06f26"}
        transparent
        opacity={0.3}
        blending={THREE.AdditiveBlending}
        depthWrite={false}
      />
    </lineSegments>
  )
}

/* ---------------- blood cells: red-gold bokeh ---------------- */
function BloodCells({ dark }: { dark: boolean }) {
  const mesh = useRef<THREE.InstancedMesh>(null)
  const COUNT = 130
  const seeds = useMemo(
    () =>
      Array.from({ length: COUNT }, (_, i) => ({
        r: 3.2 + ((i * 7919) % 100) / 100 * 5.5,
        theta: (i * 2.399963) % (Math.PI * 2),
        y: ((i * 457) % 100) / 100 * 8 - 4,
        speed: 0.05 + ((i * 331) % 100) / 100 * 0.12,
        tilt: ((i * 97) % 100) / 100 * Math.PI,
        scale: 0.6 + ((i * 613) % 100) / 100 * 0.8,
      })),
    [],
  )
  const dummy = useMemo(() => new THREE.Object3D(), [])
  useFrame(({ clock }) => {
    const m = mesh.current
    if (!m) return
    const t = clock.elapsedTime
    seeds.forEach((c, i) => {
      const a = c.theta + t * c.speed * 0.25
      dummy.position.set(Math.cos(a) * c.r, c.y + Math.sin(t * 0.3 + c.tilt) * 0.4, Math.sin(a) * c.r)
      dummy.rotation.set(t * c.speed + c.tilt, t * c.speed * 0.7, c.tilt)
      dummy.scale.setScalar(c.scale)
      dummy.updateMatrix()
      m.setMatrixAt(i, dummy.matrix)
    })
    m.instanceMatrix.needsUpdate = true
  })
  return (
    <instancedMesh ref={mesh} args={[undefined, undefined, COUNT]}>
      <torusGeometry args={[0.1, 0.045, 8, 20]} />
      <meshStandardMaterial
        color={dark ? "#7a2410" : "#c98a5a"}
        emissive="#f5a45c"
        emissiveIntensity={dark ? 0.3 : 0.15}
        roughness={0.4}
        transparent
        opacity={dark ? 0.85 : 0.6}
      />
    </instancedMesh>
  )
}

/* ---------------- capillary rivers of light (kept clear of the camera) ---------------- */
function Capillaries({ dark }: { dark: boolean }) {
  const mats = useRef<THREE.MeshBasicMaterial[]>([])
  const tubes = useMemo(() => {
    const list: THREE.TubeGeometry[] = []
    for (let i = 0; i < 4; i++) {
      const a = (i / 4) * Math.PI * 2
      const curve = new THREE.CatmullRomCurve3([
        new THREE.Vector3(Math.cos(a) * 1.2, 0.2, Math.sin(a) * 1.2),
        new THREE.Vector3(Math.cos(a) * 2.2, 1.0 + i * 0.25, Math.sin(a) * 2.0),
        new THREE.Vector3(Math.cos(a + 0.6) * 3.3, 1.6 - i * 0.35, Math.sin(a + 0.6) * 3.0),
        new THREE.Vector3(Math.cos(a + 1.1) * 4.3, 2.1 - i * 0.5, Math.sin(a + 1.1) * 3.9),
      ])
      list.push(new THREE.TubeGeometry(curve, 48, 0.012 + i * 0.003, 6, false))
    }
    return list
  }, [])
  useFrame(({ clock }) => {
    mats.current.forEach((m, i) => {
      if (m) m.opacity = (dark ? 0.16 : 0.22) + Math.abs(Math.sin(clock.elapsedTime * 0.9 + i * 1.4)) * (dark ? 0.22 : 0.16)
    })
  })
  return (
    <group>
      {tubes.map((geo, i) => (
        <mesh key={i} geometry={geo}>
          <meshBasicMaterial
            ref={(m) => { if (m) mats.current[i] = m as THREE.MeshBasicMaterial }}
            color="#f5a45c"
            transparent
            opacity={0.2}
            blending={THREE.AdditiveBlending}
            depthWrite={false}
          />
        </mesh>
      ))}
    </group>
  )
}

/* ---------------- organ markers (click → knowledge card) ---------------- */
function OrganMarkers({ dark, onFocusMarker }: { dark: boolean; onFocusMarker: (i: number) => void }) {
  return (
    <group>
      {MARKERS.map((m, i) => (
        <group key={m.label} position={m.pos}>
          <mesh
            onClick={(e) => {
              e.stopPropagation()
              onFocusMarker(i)
              window.dispatchEvent(new CustomEvent("vl-organ", { detail: m.label }))
            }}
          >
            <sphereGeometry args={[0.07, 16, 16]} />
            <meshBasicMaterial color={m.color} />
          </mesh>
          <mesh onClick={(e) => { e.stopPropagation(); onFocusMarker(i); window.dispatchEvent(new CustomEvent("vl-organ", { detail: m.label })) }}>
            <sphereGeometry args={[0.26, 8, 8]} />
            <meshBasicMaterial visible={false} />
          </mesh>
          <Html center distanceFactor={11} style={{ pointerEvents: "none" }}>
            <span className="scene-tag" style={{ color: dark ? undefined : "#3a3c40" }}>{m.label}</span>
          </Html>
        </group>
      ))}
    </group>
  )
}

/* ---------------- the world ---------------- */
function LivingBody() {
  const world = useRef<THREE.Group>(null)
  const input = useSceneInput()
  const dark = useDarkScene()
  const zoomRef = useRef(0)
  const zoomModuleRef = useRef<string | null>(null)

  // dock → module zoom (ASCULA dives into the heart)
  useEffect(() => {
    const onZoom = (e: Event) => {
      const mod = String((e as CustomEvent).detail || "")
      zoomRef.current = mod === "ascula" ? 1 : 0
      zoomModuleRef.current = mod === "fusion" ? null : mod
    }
    window.addEventListener("vl-zoom-module", onZoom)
    return () => window.removeEventListener("vl-zoom-module", onZoom)
  }, [])

  useFrame(({ camera, clock }, delta) => {
    const t = clock.elapsedTime
    const w = world.current
    if (w) {
      w.rotation.y = THREE.MathUtils.damp(w.rotation.y, input.scroll * Math.PI * 0.7 + input.mouse.x * 0.06 + input.drag * 0.6, 3, delta)
    }
    // the scene IS the navigation: each module dives to its own anchor
    const anchors: Record<string, [number, number, number, number, number]> = {
      ascula: [0.9, -0.35, 3.1, 0.4, 0.1],      // into the heart
      reflex: [-2.6, 1.9, 4.6, -1.2, 1.4],      // into the neuron forest
      cortex: [3.2, -0.6, 4.2, 1.6, 0.2],       // into the cell field
      marrow: [1.6, -2.2, 4.8, 0.7, -1.1],      // into the capillary bed
    }
    const a = zoomModuleRef.current ? anchors[zoomModuleRef.current] : null
    const targetZ = a ? a[2] : 7.6 + input.scroll * 1.6
    const targetY = (a ? a[1] : 0.2 + input.scroll * 0.5) + input.mouse.y * -0.3 + Math.sin(t * 0.4) * 0.12
    const targetX = (a ? a[0] : 0) + input.mouse.x * 0.4
    camera.position.x = THREE.MathUtils.damp(camera.position.x, targetX, 2.0, delta)
    camera.position.y = THREE.MathUtils.damp(camera.position.y, targetY, 2.0, delta)
    camera.position.z = THREE.MathUtils.damp(camera.position.z, targetZ, 2.0, delta)
    camera.lookAt(a ? a[3] : 0, a ? a[4] : 0.2, 0)
  })

  return (
    <>
      <ambientLight intensity={dark ? 0.25 : 0.55} />
      <directionalLight position={[6, 8, 6]} intensity={dark ? 0.35 : 0.7} color="#ffd9b0" />
      <Heart dark={dark} />
      <NeuronForest dark={dark} />
      <BloodCells dark={dark} />
      <Capillaries dark={dark} />
      <OrganMarkers dark={dark} onFocusMarker={() => {}} />
      <Sparkles count={110} scale={[11, 7, 11]} size={2} speed={0.22} color="#f5a45c" opacity={dark ? 0.5 : 0.3} />
      <Html position={[-2.6, 2.5, -1]} center distanceFactor={12} style={{ pointerEvents: "none" }}>
        <span className="scene-tag" style={{ color: dark ? undefined : "#3a3c40" }}>NERVOUS SYSTEM · ACTIVE</span>
      </Html>
      <EffectComposer>
        <Bloom intensity={dark ? 1.0 : 0.32} luminanceThreshold={dark ? 0.2 : 0.55} luminanceSmoothing={0.3} mipmapBlur />
        <Vignette eskil={false} offset={0.18} darkness={dark ? 0.85 : 0.4} />
      </EffectComposer>
    </>
  )
}

export default function LivingBodyScene() {
  return (
    <Canvas
      dpr={[1, 1.75]}
      camera={{ position: [0, 0.2, 7.6], fov: 46 }}
      gl={{ antialias: true, alpha: true, powerPreference: "high-performance" }}
      style={{ position: "absolute", inset: 0 }}
    >
      <LivingBody />
    </Canvas>
  )
}
