import { useMemo, useRef } from "react"
import { Canvas, useFrame } from "@react-three/fiber"
import { Html, Instance, Instances, MeshDistortMaterial, Sparkles } from "@react-three/drei"
import { Bloom, EffectComposer } from "@react-three/postprocessing"
import * as THREE from "three"
import { useDarkScene, useSceneInput } from "./SceneCanvas"

/* Vitalis Garden — a bioluminescent cellular field: a breathing luminous
   body at the center, 220 drifting cells rising around it like plankton,
   soft spore particles everywhere. Organic, calm, alive. Dark theme is the
   night pond; light theme is a morning pond — deeper greens on mint paper. */

const CELLS = 220

type CellSeed = { x: number; z: number; y: number; speed: number; size: number; phase: number; color: string }

function CellField({ dark }: { dark: boolean }) {
  const group = useRef<THREE.Group>(null)
  const input = useSceneInput()

  const cells = useMemo<CellSeed[]>(() => {
    const palette = dark
      ? ["#2ce6b8", "#57d9a8", "#7fd6b8", "#b8e986"]
      : ["#0e6b52", "#149a76", "#2fae88", "#6fae4e"]
    return Array.from({ length: CELLS }, () => {
      const r = 1.7 + Math.random() * 3.1
      const a = Math.random() * Math.PI * 2
      return {
        x: Math.cos(a) * r,
        z: Math.sin(a) * r,
        y: (Math.random() - 0.5) * 5.4,
        speed: 0.14 + Math.random() * 0.3,
        size: 0.028 + Math.random() * 0.062,
        phase: Math.random() * Math.PI * 2,
        color: palette[Math.floor(Math.random() * palette.length)],
      }
    })
  }, [dark])

  const refs = useRef<(THREE.Mesh | null)[]>([])

  useFrame(({ clock }, delta) => {
    const g = group.current
    if (!g) return
    const t = clock.elapsedTime
    g.rotation.y = THREE.MathUtils.damp(g.rotation.y, t * 0.045 + input.scroll * Math.PI * 0.8 + input.mouse.x * 0.1, 3, delta)
    g.rotation.x = THREE.MathUtils.damp(g.rotation.x, input.mouse.y * 0.04, 3, delta)
    refs.current.forEach((m, i) => {
      if (!m) return
      const c = cells[i]
      m.position.y += c.speed * delta
      if (m.position.y > 2.8) m.position.y = -2.8
      m.position.x = c.x + Math.sin(t * 0.5 + c.phase) * 0.18
      m.position.z = c.z + Math.cos(t * 0.4 + c.phase) * 0.18
    })
  })

  return (
    <group ref={group}>
      <Instances limit={CELLS} range={CELLS}>
        <sphereGeometry args={[1, 12, 12]} />
        <meshStandardMaterial roughness={0.35} emissiveIntensity={0.9} />
        {cells.map((c, i) => (
          <Instance
            key={i}
            ref={(el) => { refs.current[i] = el as THREE.Mesh | null }}
            position={[c.x, c.y, c.z]}
            scale={c.size}
            color={c.color}
          />
        ))}
      </Instances>
    </group>
  )
}

function Garden() {
  const body = useRef<THREE.Mesh>(null)
  const dark = useDarkScene()
  useFrame(({ clock }, delta) => {
    const m = body.current
    if (!m) return
    const t = clock.elapsedTime
    const breathe = 1 + Math.sin(t * 0.8) * 0.04
    m.scale.setScalar(THREE.MathUtils.damp(m.scale.x, breathe, 4, delta))
    m.rotation.y = t * 0.1
  })

  return (
    <>
      <ambientLight intensity={0.32} />
      <pointLight position={[0, 0, 0]} color={dark ? "#2ce6b8" : "#0e6b52"} intensity={dark ? 18 : 10} distance={12} decay={2} />
      <mesh ref={body}>
        <sphereGeometry args={[1.02, 64, 64]} />
        <MeshDistortMaterial
          color={dark ? "#0f3d33" : "#bfe3d2"}
          emissive={dark ? "#2ce6b8" : "#0e6b52"}
          emissiveIntensity={dark ? 0.5 : 0.3}
          distort={0.42}
          speed={1.1}
          roughness={0.25}
          metalness={0.08}
        />
      </mesh>
      <CellField dark={dark} />
      <Sparkles count={dark ? 200 : 120} scale={[10, 5.5, 10]} size={2.2} speed={0.3} color={dark ? "#8fe6c8" : "#0e6b52"} opacity={dark ? 0.55 : 0.3} />
      <Sparkles count={dark ? 50 : 30} scale={[7, 4, 7]} size={3} speed={0.2} color="#b8e986" opacity={dark ? 0.4 : 0.25} />
      <Html position={[0, 1.75, 0]} center distanceFactor={11} style={{ pointerEvents: "none" }}>
        <span className="scene-tag">OJAS · VITAL ESSENCE</span>
      </Html>
      <EffectComposer>
        <Bloom intensity={dark ? 0.6 : 0.2} luminanceThreshold={dark ? 0.2 : 0.55} luminanceSmoothing={0.3} mipmapBlur />
      </EffectComposer>
    </>
  )
}

export default function GardenScene() {
  return (
    <Canvas
      dpr={[1, 1.75]}
      camera={{ position: [0, 0.3, 8], fov: 42 }}
      gl={{ antialias: true, alpha: true, powerPreference: "high-performance" }}
      style={{ position: "absolute", inset: 0 }}
    >
      <Garden />
    </Canvas>
  )
}
