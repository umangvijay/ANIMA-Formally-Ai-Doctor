import { useRef } from "react"
import { Canvas, useFrame } from "@react-three/fiber"
import { Html, Sparkles, Stars } from "@react-three/drei"
import { Bloom, EffectComposer } from "@react-three/postprocessing"
import * as THREE from "three"
import { useDarkScene, useSceneInput } from "./SceneCanvas"

/* Body Orrery — the landing hero: six organ bodies orbiting a warm vitals
   core, a starfield of indexed knowledge behind them. Scroll orbits the
   camera; the cursor adds gentle parallax. All geometry is procedural. */

type Organ = { label: string; color: string; size: number; orbit: number; speed: number; tilt: number }

const ORGANS: Organ[] = [
  { label: "HEART",   color: "#e07a5f", size: 0.34, orbit: 2.1,  speed: 0.5,  tilt: 0.0 },
  { label: "LUNGS",   color: "#8fbc98", size: 0.3,  orbit: 2.75, speed: 0.38, tilt: 0.12 },
  { label: "LIVER",   color: "#c77e32", size: 0.3,  orbit: 3.4,  speed: 0.3,  tilt: -0.08 },
  { label: "KIDNEY",  color: "#4ec9a9", size: 0.24, orbit: 4.0,  speed: 0.24, tilt: 0.18 },
  { label: "BRAIN",   color: "#d9c9a8", size: 0.26, orbit: 4.6,  speed: 0.2,  tilt: -0.15 },
  { label: "THYROID", color: "#e3b075", size: 0.18, orbit: 5.15, speed: 0.16, tilt: 0.1 },
]

function OrganBody({ organ, index }: { organ: Organ; index: number }) {
  const group = useRef<THREE.Group>(null)
  const phase = index * 1.7
  useFrame(({ clock }) => {
    const g = group.current
    if (!g) return
    const t = clock.elapsedTime
    const a = t * organ.speed + phase
    g.position.set(
      Math.cos(a) * organ.orbit,
      Math.sin(t * 0.6 + phase) * 0.22 + organ.tilt * organ.orbit * 0.4,
      Math.sin(a) * organ.orbit,
    )
    g.rotation.y = t * 0.35
  })
  return (
    <group ref={group}>
      <mesh>
        <icosahedronGeometry args={[organ.size, 1]} />
        <meshStandardMaterial color={organ.color} emissive={organ.color} emissiveIntensity={0.55} flatShading roughness={0.45} />
      </mesh>
      <mesh scale={1.35}>
        <icosahedronGeometry args={[organ.size, 1]} />
        <meshBasicMaterial color={organ.color} wireframe transparent opacity={0.16} />
      </mesh>
      <Html center distanceFactor={11} style={{ pointerEvents: "none" }}>
        <span className="scene-tag">{organ.label}</span>
      </Html>
    </group>
  )
}

function Orrery() {
  const group = useRef<THREE.Group>(null)
  const cam = useRef({ rot: 0, z: 9.2, y: 0.5 })
  const input = useSceneInput()
  const dark = useDarkScene()

  useFrame(({ camera, clock }, delta) => {
    const g = group.current
    if (!g) return
    const t = clock.elapsedTime
    const targetRot = input.scroll * Math.PI * 1.25 + input.mouse.x * 0.14
    g.rotation.y = THREE.MathUtils.damp(g.rotation.y, targetRot + t * 0.05, 3, delta)
    g.rotation.x = THREE.MathUtils.damp(g.rotation.x, 0.14 + input.mouse.y * 0.05, 3, delta)
    cam.current.z = THREE.MathUtils.damp(cam.current.z, 9.2 - input.scroll * 2.4, 3, delta)
    cam.current.y = THREE.MathUtils.damp(cam.current.y, 0.5 + input.scroll * 0.9, 3, delta)
    camera.position.set(0, cam.current.y, cam.current.z)
    camera.lookAt(0, 0, 0)
  })

  return (
    <>
      <ambientLight intensity={0.4} />
      <directionalLight position={[4, 6, 6]} intensity={0.7} color="#f6f1e7" />
      <group ref={group}>
        {/* the vitals core */}
        <mesh>
          <sphereGeometry args={[0.55, 48, 48]} />
          <meshStandardMaterial color="#3a2410" emissive="#e8a24b" emissiveIntensity={dark ? 2.1 : 0.7} roughness={0.3} />
        </mesh>
        <pointLight color="#e8a24b" intensity={dark ? 26 : 9} distance={18} decay={2} />
        <Sparkles count={70} scale={[3.2, 3.2, 3.2]} size={2.6} speed={0.4} color="#e8a24b" />
        {/* orbit rings */}
        {ORGANS.map((o) => (
          <mesh key={o.label} rotation={[-Math.PI / 2 + o.tilt, 0, 0]}>
            <torusGeometry args={[o.orbit, 0.0045, 6, 128]} />
            <meshBasicMaterial color="#4ec9a9" transparent opacity={dark ? 0.16 : 0.3} />
          </mesh>
        ))}
        {ORGANS.map((o, i) => (
          <OrganBody key={o.label} organ={o} index={i} />
        ))}
      </group>
      <Stars radius={70} depth={45} count={2400} factor={3.2} saturation={0} fade speed={0.6} />
      <EffectComposer>
        <Bloom intensity={dark ? 0.85 : 0.28} luminanceThreshold={dark ? 0.22 : 0.55} luminanceSmoothing={0.25} mipmapBlur />
      </EffectComposer>
    </>
  )
}

export default function OrreryScene() {
  return (
    <Canvas
      dpr={[1, 1.75]}
      camera={{ position: [0, 0.5, 9.2], fov: 42 }}
      gl={{ antialias: true, alpha: true, powerPreference: "high-performance" }}
      style={{ position: "absolute", inset: 0 }}
    >
      <Orrery />
    </Canvas>
  )
}
