import { useEffect, useMemo, useRef, useState } from "react"
import { Canvas, useFrame } from "@react-three/fiber"
import { Html } from "@react-three/drei"
import * as THREE from "three"
import { useDarkScene } from "./SceneCanvas"
import type { SceneFocus, SceneTelemetry } from "../views/Home"

type Props = { mobile: boolean; zoom: number; orbit: number; focus: SceneFocus; onFocus: (v: SceneFocus) => void; tempo: number; paused: boolean; onTelemetry: (value: SceneTelemetry) => void }
const COUNT = 200
const origin = new THREE.Vector3(2.9, 0.35, 0)
function shape(t: number, kind: number) {
  if (kind === 0) return new THREE.Vector3(Math.pow(Math.sin(t), 3) * 1.05, (13 * Math.cos(t) - 5 * Math.cos(2*t) - 2 * Math.cos(3*t) - Math.cos(4*t)) * 0.07, 0)
  if (kind === 1) return new THREE.Vector3(Math.sin(t) * (0.65 + 0.3 * Math.abs(Math.sin(t))), Math.cos(t) * 1.05 - 0.18 * Math.cos(t*2), 0)
  return new THREE.Vector3(Math.cos(t) * (0.95 + 0.07 * Math.sin(t*12)), Math.sin(t) * (0.8 + 0.08*Math.cos(t*9)), 0)
}
function Room({ mobile, zoom, orbit, focus, onFocus, tempo, paused, onTelemetry }: Props) {
  const dark = useDarkScene()
  const time = useRef(4)
  const lastTelemetry = useRef(-1)
  const look = useRef(new THREE.Vector3(-1.5, 0, 0))
  const lookTarget = useRef(new THREE.Vector3())
  const needle = useRef<THREE.Group>(null)
  const wave = useRef<THREE.BufferGeometry>(null)
  const [hovered, setHovered] = useState(false)
  useEffect(() => {
    const canvas = document.querySelector<HTMLCanvasElement>(".auscula-scene canvas")
    if (canvas) canvas.style.cursor = hovered ? "pointer" : "grab"
    return () => { if (canvas) canvas.style.cursor = "" }
  }, [hovered])
  const globe = useRef<THREE.Group>(null)
  const sheet = useRef<THREE.Mesh>(null)
  const outline = useRef<THREE.BufferGeometry>(null)
  const stitches = useRef<THREE.Group>(null)
  const label = useRef<HTMLSpanElement>(null)
  const arcs = useRef<THREE.Group>(null)
  const particles = useRef<THREE.Points>(null)
  const color = dark ? "#7dd8f0" : "#14627c"
  const waveVertices = useMemo(() => new Float32Array(240 * 2 * 3), [])
  const shapes = useMemo(() => [0,1,2].map(kind => Array.from({ length: COUNT + 1 }, (_, i) => shape(i / COUNT * Math.PI * 2, kind))), [])
  const vertices = useMemo(() => new Float32Array((COUNT + 1) * 3), [])
  const strands = useMemo(() => Array.from({ length: 12 }, (_, i) => {
    const y = -1.25 + i * 0.225
    return new THREE.CatmullRomCurve3([
      new THREE.Vector3(Math.cos(i * 0.65) * 1.35, Math.sin(i * 0.65) * 1.35, 0.3),
      new THREE.Vector3(1.5, y + Math.sin(i) * 0.55, 0.7 + Math.sin(i) * 0.3),
      new THREE.Vector3(2.1, y, 0.45),
      new THREE.Vector3(origin.x - 0.3 + (i % 3) * 0.4, origin.y + y, 0.12),
    ])
  }), [])
  const dust = useMemo(() => {
    const data = new Float32Array(210 * 3)
    for (let i=0;i<210;i++) { data[i*3] = Math.sin(i*127.1)*9; data[i*3+1] = Math.cos(i*311.7)*5; data[i*3+2] = -1 - (i%13)*0.6 }
    return data
  }, [])
  const targetRef = useRef(new THREE.Vector3())
  useFrame(({ camera, pointer, size }, delta) => {
    if (!paused) time.current += Math.min(delta, 0.05) * tempo / 72
    const t = time.current
    const target = targetRef.current
    // Fit the complete world to the actual aspect ratio before applying bounded zoom.
    const aspect = size.width / Math.max(1, size.height)
    const fit = Math.max(8.8, (mobile ? 7.6 : 12.4) / (2 * Math.tan(23 * Math.PI / 180) * aspect))
    const cameraFocus = mobile ? "chorus" : focus
    const distance = (cameraFocus === "chorus" ? fit : Math.max(5.9, 4.2 / (2 * Math.tan(23 * Math.PI / 180) * aspect))) / zoom
    const centerX = cameraFocus === "planet" ? 0 : cameraFocus === "blueprint" ? 2.9 : mobile ? 1.2 : -1.5
    target.set(centerX + Math.sin(orbit) * distance, mobile ? 1.4 : 0.3, Math.cos(orbit) * distance)
    if (!paused && !mobile) { target.x += pointer.x * 0.22; target.y += pointer.y * 0.15 }
    camera.position.lerp(target, paused ? 1 : 1 - Math.exp(-delta * 2.5))
    lookTarget.current.set(cameraFocus === "planet" ? (mobile ? 0 : -0.8) : cameraFocus === "blueprint" ? (mobile ? 2.9 : 2.1) : mobile ? 1.2 : -1.5, mobile ? 1.4 : 0, 0)
    look.current.lerp(lookTarget.current, paused ? 1 : 1 - Math.exp(-delta * 2.5))
    camera.lookAt(look.current)
    if (needle.current) needle.current.rotation.z = Math.sin(t * 0.35) * 1.1
    if (globe.current) globe.current.rotation.y = t * 0.07
    if (arcs.current) arcs.current.children.forEach((child, i) => {
      const mesh = child as THREE.Mesh
      mesh.geometry.setDrawRange(0, Math.floor(Math.min(1, Math.max(0, ((t * 0.25) % 12) - i)) * mesh.geometry.index!.count))
    })
    const cycle = t / 6
    const kind = Math.floor(cycle) % 3
    const k = THREE.MathUtils.smoothstep(cycle % 1, 0.5, 0.95)
    for (let i=0;i<=COUNT;i++) {
      const angle = i / COUNT * Math.PI * 2
      const a = shapes[kind][i], b = shapes[(kind+1)%3][i]
      outline.current?.attributes.position.setXYZ(i, a.x + (b.x-a.x)*k, a.y + (b.y-a.y)*k, Math.sin(angle*4 + t) * 0.045)
    }
    if (outline.current) { outline.current.attributes.position.needsUpdate = true; outline.current.setDrawRange(0, Math.floor((0.25 + Math.min(0.75, (cycle%1)*3))* (COUNT+1))) }
    if (sheet.current) {
      const pos = sheet.current.geometry.attributes.position
      for (let i=0;i<pos.count;i++) pos.setZ(i, Math.sin(pos.getX(i)*2 + t)*0.10 + Math.cos(pos.getY(i)*2 + t)*0.07)
      pos.needsUpdate = true
      sheet.current.geometry.computeVertexNormals()
    }
    stitches.current?.children.forEach((child, i) => child.position.copy(strands[i].getPoint((t*0.24+i/12)%1)))
    if (label.current) label.current.textContent = ["01 / CARDIAC", "02 / PULMONARY", "03 / NEURAL"][k > 0.5 ? (kind+1)%3 : kind]
    if (Math.floor(t * 4) !== lastTelemetry.current) {
      lastTelemetry.current = Math.floor(t * 4)
      onTelemetry({ shape: ["CARDIAC", "PULMONARY", "NEURAL"][k > 0.5 ? (kind+1)%3 : kind], progress: Math.floor((cycle % 1)*100), phase: cycle % 1 < 0.25 ? "DRAWING" : cycle % 1 < 0.5 ? "HOLDING" : "TRANSFORMING" })
    }
    if (wave.current) {
      for (let i = 0; i < 240; i++) {
        for (let end = 0; end < 2; end++) {
          const x = (i + end) / 240 * 8 - 2.5
          const pulse = Math.sin(x * 5 - t * 4) * Math.pow(Math.max(0, Math.cos(x * 2 - t * 2)), 8)
          wave.current.attributes.position.setXYZ(i * 2 + end, x, -1.9 + pulse * 0.3, 0.2 + Math.sin(x - t * 0.4) * 0.3)
        }
      }
      wave.current.attributes.position.needsUpdate = true
    }
    if (particles.current) particles.current.rotation.z = t * 0.006
  })
  return <>
    <ambientLight intensity={dark ? 0.8 : 1.5} />
    <pointLight position={[-2, 4, 5]} intensity={26} color="#7dd8f0" />
    <pointLight position={[4, -2, 2]} intensity={10} color="#d9f6ff" />
    <group ref={globe} onPointerOver={() => setHovered(true)} onPointerOut={() => setHovered(false)} onClick={e => { e.stopPropagation(); onFocus("planet") }}>
      <mesh><sphereGeometry args={[1.28, 64, 48]} /><meshStandardMaterial color={dark ? "#071b28" : "#b8dce6"} metalness={0.6} roughness={0.38} /></mesh>
      <mesh><sphereGeometry args={[1.30, 32, 20]} /><meshBasicMaterial color={color} wireframe transparent opacity={0.14} /></mesh>
      <mesh><sphereGeometry args={[1.39, 48, 32]} /><meshBasicMaterial color={color} transparent opacity={0.045} side={THREE.BackSide} /></mesh>
      <group ref={arcs}>{Array.from({length: 10}, (_,i) => <mesh key={i} rotation={[i*0.34, i*0.73, i*0.12]}><torusGeometry args={[1.34+i*0.013, 0.008, 6, 180]} /><meshBasicMaterial color={color} transparent opacity={0.7} /></mesh>)}</group>
    </group>
    <group position={[1.25, 2.35, -0.8]} onPointerOver={() => setHovered(true)} onPointerOut={() => setHovered(false)} onClick={e => { e.stopPropagation(); onFocus("planet") }}>
      <mesh><torusGeometry args={[0.48, 0.025, 12, 80]} /><meshStandardMaterial color={color} metalness={0.8} roughness={0.24} /></mesh>
      <mesh><circleGeometry args={[0.46, 64]} /><meshPhysicalMaterial color={dark ? "#163342" : "#deeff6"} transparent opacity={0.32} roughness={0.15} side={THREE.DoubleSide} /></mesh>
      {Array.from({ length:24 }, (_,i) => <mesh key={i} position={[Math.sin(i*Math.PI/12)*0.4,Math.cos(i*Math.PI/12)*0.4,0.035]} rotation={[0,0,-i*Math.PI/12]}><boxGeometry args={[0.009,i%3 === 0 ? 0.08 : 0.035,0.01]} /><meshBasicMaterial color={color} /></mesh>)}
      <group ref={needle}><mesh position={[0,0.15,0.06]}><boxGeometry args={[0.014,0.32,0.018]} /><meshBasicMaterial color={color} /></mesh></group>
      <mesh position={[0,0,0.07]}><sphereGeometry args={[0.035,12,12]} /><meshBasicMaterial color={color} /></mesh>
    </group>
    <group position={origin} onPointerOver={() => setHovered(true)} onPointerOut={() => setHovered(false)} onClick={e => { e.stopPropagation(); onFocus("blueprint") }}>
      <mesh position={[0,0,-0.08]}><planeGeometry args={[2.85,3.4]} /><meshPhysicalMaterial color={dark ? "#102b3e" : "#dceef5"} transparent opacity={0.18} roughness={0.2} metalness={0.15} side={THREE.DoubleSide} depthWrite={false} /></mesh>
      <mesh ref={sheet}><planeGeometry args={[2.85, 3.4, 24, 24]} /><meshStandardMaterial color={dark ? "#123245" : "#c9e5ec"} wireframe transparent opacity={0.18} side={THREE.DoubleSide} /></mesh>
      <lineLoop position={[0, 0, 0.18]} frustumCulled={false}><bufferGeometry ref={outline}><bufferAttribute attach="attributes-position" args={[vertices,3]} /></bufferGeometry><lineBasicMaterial color={color} /></lineLoop>
      <Html position={[0, 1.95, 0]} center style={{pointerEvents:"none"}}><span className="scene-tag">AUSCULA / LIVING BLUEPRINT</span></Html>
      <Html position={[0, -1.95, 0]} center style={{pointerEvents:"none"}}><span className="scene-tag" ref={label}>01 / CARDIAC</span></Html>
    </group>
    {strands.map((curve,i) => <mesh key={i}><tubeGeometry args={[curve, 64, 0.004, 4, false]} /><meshBasicMaterial color={color} transparent opacity={0.24 + (i%3)*0.12} /></mesh>)}
    <group ref={stitches}>{strands.map((_,i) => <mesh key={i}><sphereGeometry args={[0.028,8,8]} /><meshBasicMaterial color={color} /></mesh>)}</group>
    <group position={[0,-2.25,-1]} rotation={[-Math.PI/2,0,0]}>
      {[2.3,3.1,4.2,5.5,7].map(r => <mesh key={r}><ringGeometry args={[r,r+0.008,120]} /><meshBasicMaterial color={color} transparent opacity={0.12} side={THREE.DoubleSide} /></mesh>)}
    </group>
    <lineSegments frustumCulled={false}><bufferGeometry ref={wave}><bufferAttribute attach="attributes-position" args={[waveVertices,3]} /></bufferGeometry><lineBasicMaterial color={color} transparent opacity={0.38} /></lineSegments>
    <points ref={particles}><bufferGeometry><bufferAttribute attach="attributes-position" args={[dust,3]} /></bufferGeometry><pointsMaterial color={color} size={0.016} transparent opacity={0.4} sizeAttenuation /></points>
  </>
}
export default function BlueprintWeaveScene(props: Props) {
  const [visible, setVisible] = useState(true)
  useEffect(() => {
    const sync = () => setVisible(!document.hidden)
    document.addEventListener("visibilitychange", sync)
    return () => document.removeEventListener("visibilitychange", sync)
  }, [])
  return <Canvas frameloop={visible ? "always" : "never"} dpr={[1,1.75]} camera={{position:[-1.5,0.1,9.4], fov:46}} gl={{antialias:true,alpha:true,powerPreference:"high-performance"}}><Room {...props} /></Canvas>
}
