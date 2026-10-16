import { useMemo, useRef } from "react"
import { Canvas, useFrame } from "@react-three/fiber"
import { Html, Instances, Instance } from "@react-three/drei"
import { Bloom, EffectComposer } from "@react-three/postprocessing"
import * as THREE from "three"
import { useSceneInput } from "./SceneCanvas"

/* Deep Scan — monochrome clinical console: a wireframe CT volume of stacked
   slices, a sweeping scan ring with its own light, a particle cloud inside,
   and a single amber "region of interest". Cool, precise, instrument-like. */

const SLICES = 42
const RADIUS = 1.7
const HEIGHT = 3.2

function ScanRing() {
  const ring = useRef<THREE.Group>(null)
  useFrame(({ clock }) => {
    const g = ring.current
    if (!g) return
    g.position.y = Math.sin(clock.elapsedTime * 0.45) * (HEIGHT / 2 - 0.15)
  })
  return (
    <group ref={ring}>
      <mesh rotation={[-Math.PI / 2, 0, 0]}>
        <torusGeometry args={[RADIUS + 0.02, 0.014, 8, 96]} />
        <meshBasicMaterial color="#f0ede4" />
      </mesh>
      <mesh rotation={[-Math.PI / 2, 0, 0]}>
        <circleGeometry args={[RADIUS + 0.02, 64]} />
        <meshBasicMaterial color="#f0ede4" transparent opacity={0.045} side={THREE.DoubleSide} depthWrite={false} />
      </mesh>
      <pointLight color="#d08a3e" intensity={14} distance={7} decay={2} />
    </group>
  )
}

function Volume() {
  const group = useRef<THREE.Group>(null)
  const cloud = useRef<THREE.Points>(null)
  const input = useSceneInput()

  const positions = useMemo(() => {
    const arr = new Float32Array(900 * 3)
    for (let i = 0; i < 900; i++) {
      const r = Math.sqrt(Math.random()) * (RADIUS - 0.12)
      const a = Math.random() * Math.PI * 2
      arr[i * 3] = Math.cos(a) * r
      arr[i * 3 + 1] = (Math.random() - 0.5) * (HEIGHT - 0.2)
      arr[i * 3 + 2] = Math.sin(a) * r
    }
    return arr
  }, [])

  useFrame(({ clock }, delta) => {
    const g = group.current
    if (!g) return
    const t = clock.elapsedTime
    g.rotation.y = THREE.MathUtils.damp(
      g.rotation.y, t * 0.07 + input.scroll * Math.PI * 0.9 + input.mouse.x * 0.1, 3, delta,
    )
    g.rotation.x = THREE.MathUtils.damp(g.rotation.x, input.mouse.y * 0.04, 3, delta)
    if (cloud.current) cloud.current.rotation.y = -t * 0.05
  })

  return (
    <group ref={group}>
      <Instances limit={SLICES} range={SLICES}>
        <torusGeometry args={[RADIUS, 0.0028, 6, 72]} />
        <meshBasicMaterial color="#cfc9ba" transparent opacity={0.14} />
        {Array.from({ length: SLICES }, (_, i) => {
          const y = -HEIGHT / 2 + (i / (SLICES - 1)) * HEIGHT
          return <Instance key={i} position={[0, y, 0]} rotation={[-Math.PI / 2, 0, 0]} scale={i % 7 === 0 ? 1.004 : 1} />
        })}
      </Instances>
      <points ref={cloud}>
        <bufferGeometry>
          <bufferAttribute attach="attributes-position" args={[positions, 3]} />
        </bufferGeometry>
        <pointsMaterial size={0.02} color="#a49f92" transparent opacity={0.5} blending={THREE.AdditiveBlending} depthWrite={false} />
      </points>
      <ScanRing />
      {/* region of interest — the one warm signal in the volume */}
      <mesh position={[0.72, 0.42, 0.34]}>
        <sphereGeometry args={[0.09, 24, 24]} />
        <meshStandardMaterial color="#3a2410" emissive="#d08a3e" emissiveIntensity={1.6} />
      </mesh>
      <Html position={[0.72, 0.72, 0.34]} center distanceFactor={10} style={{ pointerEvents: "none" }}>
        <span className="scene-tag warn">ROI · 0.8 CM · REVIEW</span>
      </Html>
      <gridHelper args={[12, 24, "#2a2c2e", "#1a1c1e"]} position={[0, -HEIGHT / 2 - 0.35, 0]} />
    </group>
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
      <ambientLight intensity={0.3} />
      <Volume />
      <EffectComposer>
        <Bloom intensity={0.55} luminanceThreshold={0.3} luminanceSmoothing={0.3} mipmapBlur />
      </EffectComposer>
    </Canvas>
  )
}
