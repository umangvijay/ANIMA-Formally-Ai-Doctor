"use client";

import { useLayoutEffect, useMemo, useRef } from "react";
import * as THREE from "three";
import { useFrame } from "@react-three/fiber";
import { Line } from "@react-three/drei";
import type { ModuleId } from "@/lib/modules";

/* ------------------------------------------------------------------ */
/* theme                                                               */
/* ------------------------------------------------------------------ */

export interface WorldTheme {
  bg: string;
  fogNear: number;
  fogFar: number;
  ambient: number;
  keyLight: number;
  heartColor: string;
  heartEmissive: string;
  heartEmissiveIntensity: number;
  glow: string;
  glowOpacity: number;
  neuron: string;
  neuronOpacity: number;
  cell: string;
  cellEmissive: string;
  nerve: string;
  nerveOpacity: number;
  pulse: string;
  synapse: string;
  cortex: string;
  cortexOpacity: number;
  focusRing: string;
}

export const NIGHT: WorldTheme = {
  bg: "#070403",
  fogNear: 13,
  fogFar: 34,
  ambient: 0.55,
  keyLight: 70,
  heartColor: "#7a2410",
  heartEmissive: "#ff5a22",
  heartEmissiveIntensity: 1.1,
  glow: "#ff7a3c",
  glowOpacity: 0.55,
  neuron: "#b0512a",
  neuronOpacity: 0.22,
  cell: "#c2451f",
  cellEmissive: "#7a2410",
  nerve: "#a8492a",
  nerveOpacity: 0.35,
  pulse: "#ffb27a",
  synapse: "#ff8a4a",
  cortex: "#b0512a",
  cortexOpacity: 0.28,
  focusRing: "#ff6b35",
};

export const DAY: WorldTheme = {
  bg: "#efe7d8",
  fogNear: 14,
  fogFar: 36,
  ambient: 1.0,
  keyLight: 30,
  heartColor: "#b34a2a",
  heartEmissive: "#d9491c",
  heartEmissiveIntensity: 0.5,
  glow: "#d9601c",
  glowOpacity: 0.22,
  neuron: "#6b3a22",
  neuronOpacity: 0.3,
  cell: "#8a4326",
  cellEmissive: "#5a2410",
  nerve: "#5f3320",
  nerveOpacity: 0.4,
  pulse: "#c2410c",
  synapse: "#b34a1c",
  cortex: "#6b3a22",
  cortexOpacity: 0.34,
  focusRing: "#c2410c",
};

export const HEART_POS = new THREE.Vector3(2.1, -0.35, 0.5);
export const CORTEX_POS = new THREE.Vector3(-5.2, 1.6, -5.2);

/* ------------------------------------------------------------------ */
/* helpers                                                             */
/* ------------------------------------------------------------------ */

function mulberry32(seed: number) {
  let a = seed >>> 0;
  return () => {
    a |= 0;
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

const glowCache = new Map<string, THREE.CanvasTexture>();

function glowTexture(color: string): THREE.CanvasTexture {
  const hit = glowCache.get(color);
  if (hit) return hit;
  const size = 256;
  const canvas = document.createElement("canvas");
  canvas.width = size;
  canvas.height = size;
  const ctx = canvas.getContext("2d")!;
  const g = ctx.createRadialGradient(size / 2, size / 2, 0, size / 2, size / 2, size / 2);
  g.addColorStop(0, color);
  g.addColorStop(0.28, color);
  g.addColorStop(1, "rgba(0,0,0,0)");
  // fade the pure color toward transparent by drawing with alpha ramp
  ctx.globalAlpha = 1;
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, size, size);
  const tex = new THREE.CanvasTexture(canvas);
  glowCache.set(color, tex);
  return tex;
}

function Glow({
  color,
  size,
  opacity,
  position,
}: {
  color: string;
  size: number;
  opacity: number;
  position?: [number, number, number];
}) {
  const tex = useMemo(() => glowTexture(color), [color]);
  return (
    <sprite position={position} scale={[size, size, 1]}>
      <spriteMaterial
        map={tex}
        transparent
        opacity={opacity}
        blending={THREE.AdditiveBlending}
        depthWrite={false}
      />
    </sprite>
  );
}

/** Translucent fresnel shell — reads as glowing tissue membrane. */
function FresnelShell({
  color,
  radius,
  intensity,
}: {
  color: string;
  radius: number;
  intensity: number;
}) {
  const mat = useRef<THREE.ShaderMaterial>(null!);
  const uniforms = useMemo(
    () => ({ uColor: { value: new THREE.Color(color) }, uIntensity: { value: intensity } }),
    [color, intensity]
  );
  return (
    <mesh>
      <sphereGeometry args={[radius, 48, 48]} />
      <shaderMaterial
        ref={mat}
        uniforms={uniforms}
        transparent
        depthWrite={false}
        blending={THREE.AdditiveBlending}
        vertexShader={`
          varying vec3 vNormal;
          varying vec3 vView;
          void main() {
            vec4 mv = modelViewMatrix * vec4(position, 1.0);
            vNormal = normalize(normalMatrix * normal);
            vView = normalize(-mv.xyz);
            gl_Position = projectionMatrix * mv;
          }
        `}
        fragmentShader={`
          uniform vec3 uColor;
          uniform float uIntensity;
          varying vec3 vNormal;
          varying vec3 vView;
          void main() {
            float f = pow(1.0 - abs(dot(vNormal, vView)), 2.6);
            gl_FragColor = vec4(uColor * f * uIntensity, f);
          }
        `}
      />
    </mesh>
  );
}

/** lub-dub heartbeat, 72 BPM, returns 0..1 */
export function heartbeat(t: number) {
  const cycle = 60 / 72;
  const p = (t % cycle) / cycle;
  const g = (x: number, m: number, s: number) => Math.exp(-((x - m) ** 2) / (2 * s * s));
  return g(p, 0.14, 0.045) + 0.45 * g(p, 0.34, 0.06);
}

/** P-QRS-T waveform over one normalized phase */
function ecg(p: number) {
  const g = (x: number, m: number, s: number) => Math.exp(-((x - m) ** 2) / (2 * s * s));
  return (
    0.14 * g(p, 0.16, 0.03) +
    (g(p, 0.315, 0.009) - 1.8 * g(p, 0.34, 0.011) + 0.9 * g(p, 0.365, 0.012)) +
    0.3 * g(p, 0.55, 0.045)
  );
}

function focusHandlers(onSelect: () => void) {
  return {
    onClick: (e: { stopPropagation: () => void }) => {
      e.stopPropagation();
      onSelect();
    },
    onPointerOver: () => {
      document.body.style.cursor = "pointer";
    },
    onPointerOut: () => {
      document.body.style.cursor = "auto";
    },
  };
}

/** Thin rotating ring marking the focused module. */
function FocusRing({ color, radius, tilt }: { color: string; radius: number; tilt: [number, number, number] }) {
  const ref = useRef<THREE.Mesh>(null!);
  useFrame((_, dt) => {
    if (ref.current) ref.current.rotation.z += dt * 0.4;
  });
  return (
    <mesh ref={ref} rotation={tilt}>
      <torusGeometry args={[radius, 0.008, 8, 128]} />
      <meshBasicMaterial color={color} transparent opacity={0.55} />
    </mesh>
  );
}

/* ------------------------------------------------------------------ */
/* heart — AUSCULA                                                     */
/* ------------------------------------------------------------------ */

function Heart({
  theme,
  time,
  active,
  onSelect,
}: {
  theme: WorldTheme;
  time: React.MutableRefObject<number>;
  active: boolean;
  onSelect: () => void;
}) {
  const core = useRef<THREE.Mesh>(null!);
  const ecgGroup = useRef<THREE.Group>(null!);
  const marker = useRef<THREE.Group>(null!);
  const handlers = focusHandlers(onSelect);

  const cycle = 60 / 72;
  const { points, curve } = useMemo(() => {
    const pts: THREE.Vector3[] = [];
    const N = 280;
    for (let i = 0; i < N; i++) {
      const a = (i / N) * Math.PI * 2;
      const p = i / N;
      const r = 2.55 + ecg(p) * 0.5;
      pts.push(new THREE.Vector3(Math.cos(a) * r, 0, Math.sin(a) * r));
    }
    return { points: pts, curve: new THREE.CatmullRomCurve3(pts, true) };
  }, []);

  useFrame(() => {
    const t = time.current;
    const beat = heartbeat(t);
    if (core.current) {
      const s = 1 + 0.055 * beat;
      core.current.scale.set(s, s * (1 - 0.035 * beat), s);
    }
    if (marker.current) {
      const u = (t / cycle) % 1;
      curve.getPointAt(u, marker.current.position);
    }
    if (ecgGroup.current) {
      ecgGroup.current.rotation.z = 0.35 + Math.sin(t * 0.11) * 0.05;
    }
  });

  return (
    <group position={HEART_POS}>
      <mesh ref={core} {...handlers}>
        <icosahedronGeometry args={[1.35, 3]} />
        <meshStandardMaterial
          color={theme.heartColor}
          emissive={theme.heartEmissive}
          emissiveIntensity={theme.heartEmissiveIntensity}
          roughness={0.42}
          metalness={0.05}
        />
      </mesh>
      <FresnelShell color={theme.glow} radius={1.72} intensity={theme.glowOpacity * 2.4} />
      <Glow color={theme.glow} size={7.5} opacity={theme.glowOpacity * 0.7} />
      <Glow color={theme.glow} size={3.6} opacity={theme.glowOpacity} />
      {active && <FocusRing color={theme.focusRing} radius={3.4} tilt={[1.15, 0, 0.35]} />}

      {/* the ECG ribbon orbiting the heart */}
      <group ref={ecgGroup} rotation={[1.15, 0, 0.35]}>
        <Line points={points} color={theme.focusRing} lineWidth={1.6} transparent opacity={0.85} />
        <group ref={marker}>
          <mesh>
            <sphereGeometry args={[0.05, 10, 10]} />
            <meshBasicMaterial color={theme.pulse} />
          </mesh>
          <Glow color={theme.pulse} size={0.7} opacity={0.9} />
        </group>
      </group>
    </group>
  );
}

/* ------------------------------------------------------------------ */
/* neurons — the knowledge web (background)                            */
/* ------------------------------------------------------------------ */

function Neurons({ theme }: { theme: WorldTheme }) {
  const { branches, tips } = useMemo(() => {
    const rng = mulberry32(42);
    const branches: THREE.Vector3[][] = [];
    const tips: THREE.Vector3[] = [];

    const grow = (start: THREE.Vector3, dir: THREE.Vector3, len: number, depth: number) => {
      const pts: THREE.Vector3[] = [start.clone()];
      let p = start.clone();
      let d = dir.clone().normalize();
      const steps = 4 + Math.floor(rng() * 3);
      for (let i = 0; i < steps; i++) {
        d.add(new THREE.Vector3(rng() - 0.5, rng() - 0.5, rng() - 0.5).multiplyScalar(0.55)).normalize();
        p = p.clone().addScaledVector(d, len);
        pts.push(p.clone());
      }
      branches.push(pts);
      if (depth > 0) {
        grow(p, d.clone().add(new THREE.Vector3(rng() - 0.5, rng() - 0.5, rng() - 0.5).multiplyScalar(0.8)), len * 0.82, depth - 1);
        if (rng() > 0.45) {
          grow(
            p,
            d.clone().add(new THREE.Vector3(rng() - 0.5, rng() - 0.5, rng() - 0.5).multiplyScalar(-0.8)),
            len * 0.78,
            depth - 1
          );
        }
      } else {
        tips.push(p.clone());
      }
    };

    for (let i = 0; i < 7; i++) {
      const theta = rng() * Math.PI * 2;
      const phi = Math.acos(2 * rng() - 1);
      const r = 8 + rng() * 4.5;
      const root = new THREE.Vector3(
        r * Math.sin(phi) * Math.cos(theta),
        (r * Math.sin(phi) * Math.sin(theta)) * 0.6,
        -Math.abs(r * Math.cos(phi)) * 0.8 - 1.5
      );
      const dir = root.clone().normalize().add(new THREE.Vector3(rng() - 0.5, rng() - 0.5, rng() - 0.5));
      grow(root, dir, 1.25, 4);
    }
    return { branches, tips };
  }, []);

  const tipRef = useRef<THREE.InstancedMesh>(null!);
  useLayoutEffect(() => {
    const m = new THREE.Matrix4();
    const q = new THREE.Quaternion();
    const s = new THREE.Vector3(1, 1, 1);
    tips.forEach((p, i) => {
      m.compose(p, q, s);
      tipRef.current.setMatrixAt(i, m);
    });
    tipRef.current.instanceMatrix.needsUpdate = true;
  }, [tips]);

  return (
    <group>
      {branches.map((pts, i) => (
        <Line
          key={i}
          points={pts}
          color={theme.neuron}
          lineWidth={1}
          transparent
          opacity={theme.neuronOpacity * (0.6 + ((i * 37) % 10) / 25)}
        />
      ))}
      <instancedMesh ref={tipRef} args={[undefined, undefined, tips.length]}>
        <sphereGeometry args={[0.035, 8, 8]} />
        <meshStandardMaterial color={theme.cell} emissive={theme.cellEmissive} emissiveIntensity={0.7} />
      </instancedMesh>
    </group>
  );
}

/* ------------------------------------------------------------------ */
/* blood cells — drifting bokeh                                        */
/* ------------------------------------------------------------------ */

function CellField({
  theme,
  time,
  count,
  radiusMin,
  radiusMax,
  size,
  speed,
  seed,
}: {
  theme: WorldTheme;
  time: React.MutableRefObject<number>;
  count: number;
  radiusMin: number;
  radiusMax: number;
  size: number;
  speed: number;
  seed: number;
}) {
  const ref = useRef<THREE.InstancedMesh>(null!);
  const group = useRef<THREE.Group>(null!);

  const data = useMemo(() => {
    const rng = mulberry32(seed);
    const arr: { pos: THREE.Vector3; rot: THREE.Euler; s: number }[] = [];
    for (let i = 0; i < count; i++) {
      const dir = new THREE.Vector3(rng() - 0.5, rng() - 0.5, rng() - 0.5).normalize();
      const r = radiusMin + rng() * (radiusMax - radiusMin);
      arr.push({
        pos: dir.multiplyScalar(r).add(new THREE.Vector3(0.8, 0, -1)),
        rot: new THREE.Euler(rng() * Math.PI, rng() * Math.PI, rng() * Math.PI),
        s: 0.7 + rng() * 0.6,
      });
    }
    return arr;
  }, [count, radiusMin, radiusMax, seed]);

  useLayoutEffect(() => {
    const m = new THREE.Matrix4();
    const q = new THREE.Quaternion();
    data.forEach((d, i) => {
      q.setFromEuler(d.rot);
      m.compose(d.pos, q, new THREE.Vector3(size * d.s, size * d.s * 0.55, size * d.s));
      ref.current.setMatrixAt(i, m);
    });
    ref.current.instanceMatrix.needsUpdate = true;
  }, [data, size]);

  useFrame(() => {
    const t = time.current;
    if (group.current) {
      group.current.rotation.y = t * speed;
      group.current.rotation.x = Math.sin(t * speed * 0.6) * 0.06;
      group.current.rotation.z = Math.sin(t * speed * 0.4) * 0.04;
    }
  });

  return (
    <group ref={group}>
      <instancedMesh ref={ref} args={[undefined, undefined, count]}>
        <sphereGeometry args={[1, 10, 8]} />
        <meshStandardMaterial
          color={theme.cell}
          emissive={theme.cellEmissive}
          emissiveIntensity={0.45}
          roughness={0.5}
        />
      </instancedMesh>
    </group>
  );
}

/* ------------------------------------------------------------------ */
/* nerves — AGENT OS: agents as pulses, MCP tools as synapses          */
/* ------------------------------------------------------------------ */

interface NerveDef {
  points: THREE.Vector3[];
  nodeUs: number[];
  pulseOffsets: number[];
  speed: number;
}

function buildNerves(): NerveDef[] {
  const v = (x: number, y: number, z: number) => new THREE.Vector3(x, y, z);
  return [
    {
      // heart -> cortex (the main trunk)
      points: [v(2.1, -0.35, 0.5), v(1.1, 0.6, -1.2), v(-0.4, 1.2, -3), v(-2.6, 1.5, -4.4), v(-5.2, 1.6, -5.2)],
      nodeUs: [0.32, 0.58, 0.84],
      pulseOffsets: [0, 0.5],
      speed: 0.055,
    },
    {
      // heart -> lower field
      points: [v(2.1, -0.35, 0.5), v(0.6, -1.6, -0.8), v(-1.8, -2.6, -1.6), v(-4.4, -2.2, -2.4)],
      nodeUs: [0.4, 0.72],
      pulseOffsets: [0.15, 0.65],
      speed: 0.065,
    },
    {
      // heart -> right field
      points: [v(2.1, -0.35, 0.5), v(4.2, 0.9, -0.6), v(5.4, -0.4, -2.2), v(4.6, -1.8, -3.6)],
      nodeUs: [0.45, 0.78],
      pulseOffsets: [0.3, 0.8],
      speed: 0.072,
    },
  ];
}

function NervePath({
  def,
  theme,
  time,
  onSelect,
}: {
  def: NerveDef;
  theme: WorldTheme;
  time: React.MutableRefObject<number>;
  onSelect: () => void;
}) {
  const curve = useMemo(() => new THREE.CatmullRomCurve3(def.points), [def]);
  const linePoints = useMemo(() => curve.getPoints(90), [curve]);
  const pulses = useRef<(THREE.Group | null)[]>([]);
  const nodes = useRef<(THREE.Mesh | null)[]>([]);
  const handlers = focusHandlers(onSelect);

  useFrame(() => {
    const t = time.current;
    const pulseUs = def.pulseOffsets.map((off) => (t * def.speed + off) % 1);
    pulseUs.forEach((u, i) => {
      const g = pulses.current[i];
      if (g) curve.getPointAt(u, g.position);
    });
    def.nodeUs.forEach((nu, i) => {
      const n = nodes.current[i];
      if (!n) return;
      const near = pulseUs.some((u) => Math.abs(u - nu) < 0.035 || Math.abs(Math.abs(u - nu) - 1) < 0.035);
      const target = near ? 1.8 : 1;
      n.scale.lerp(new THREE.Vector3(target, target, target), 0.25);
    });
  });

  return (
    <group>
      {/* invisible fat tube = generous click target */}
      <mesh {...handlers}>
        <tubeGeometry args={[curve, 40, 0.22, 6, false]} />
        <meshBasicMaterial transparent opacity={0} depthWrite={false} />
      </mesh>
      <Line points={linePoints} color={theme.nerve} lineWidth={1.2} transparent opacity={theme.nerveOpacity} />
      {def.pulseOffsets.map((_, i) => (
        <group key={i} ref={(el) => (pulses.current[i] = el)}>
          <mesh>
            <sphereGeometry args={[0.05, 10, 10]} />
            <meshBasicMaterial color={theme.pulse} />
          </mesh>
          <Glow color={theme.pulse} size={0.8} opacity={0.85} />
        </group>
      ))}
      {def.nodeUs.map((u, i) => {
        const p = curve.getPointAt(u);
        return (
          <group key={`n${i}`} position={p}>
            <mesh ref={(el) => (nodes.current[i] = el)} {...handlers}>
              <octahedronGeometry args={[0.13, 0]} />
              <meshStandardMaterial
                color={theme.synapse}
                emissive={theme.synapse}
                emissiveIntensity={1.2}
                roughness={0.3}
              />
            </mesh>
            <Glow color={theme.synapse} size={0.6} opacity={0.4} />
          </group>
        );
      })}
    </group>
  );
}

/* ------------------------------------------------------------------ */
/* cortex — ATELIER / resume                                           */
/* ------------------------------------------------------------------ */

function Cortex({
  theme,
  time,
  active,
  onSelect,
}: {
  theme: WorldTheme;
  time: React.MutableRefObject<number>;
  active: boolean;
  onSelect: () => void;
}) {
  const knot = useRef<THREE.Mesh>(null!);
  const strands = useRef<(THREE.Mesh | null)[]>([]);
  const handlers = focusHandlers(onSelect);
  const strandDefs = useMemo(() => {
    const rng = mulberry32(7);
    return Array.from({ length: 6 }, () => ({
      radius: 2.1 + rng() * 0.8,
      tilt: rng() * Math.PI,
      yaw: rng() * Math.PI * 2,
      speed: 0.1 + rng() * 0.12,
      off: rng() * Math.PI * 2,
    }));
  }, []);

  useFrame(() => {
    const t = time.current;
    if (knot.current) {
      knot.current.rotation.y = t * 0.06;
      knot.current.rotation.x = 0.6 + Math.sin(t * 0.13) * 0.1;
    }
    strandDefs.forEach((d, i) => {
      const m = strands.current[i];
      if (!m) return;
      const a = t * d.speed + d.off;
      m.position.set(Math.cos(a) * d.radius, Math.sin(a) * d.radius * 0.35, Math.sin(a) * d.radius);
      m.rotation.set(d.tilt, a + d.yaw, 0);
    });
  });

  return (
    <group position={CORTEX_POS}>
      <mesh ref={knot} {...handlers}>
        <torusKnotGeometry args={[1.45, 0.4, 140, 18, 2, 3]} />
        <meshBasicMaterial wireframe transparent opacity={theme.cortexOpacity} color={theme.cortex} />
      </mesh>
      <mesh {...handlers}>
        <sphereGeometry args={[2.0, 12, 12]} />
        <meshBasicMaterial transparent opacity={0} depthWrite={false} />
      </mesh>
      <Glow color={theme.cortex} size={5} opacity={theme.glowOpacity * 0.4} />
      {active && <FocusRing color={theme.focusRing} radius={2.9} tilt={[1.2, 0.4, 0]} />}
      {strandDefs.map((_, i) => (
        <mesh key={i} ref={(el) => (strands.current[i] = el)}>
          <sphereGeometry args={[0.05, 8, 8]} />
          <meshBasicMaterial color={theme.synapse} />
        </mesh>
      ))}
    </group>
  );
}

/* ------------------------------------------------------------------ */
/* world root                                                          */
/* ------------------------------------------------------------------ */

export default function World({
  theme,
  time,
  selected,
  onSelect,
}: {
  theme: WorldTheme;
  time: React.MutableRefObject<number>;
  selected: ModuleId | null;
  onSelect: (id: ModuleId | null) => void;
}) {
  const nerves = useMemo(buildNerves, []);
  return (
    <group>
      <Neurons theme={theme} />
      <CellField
        theme={theme}
        time={time}
        count={110}
        radiusMin={3.5}
        radiusMax={12}
        size={0.075}
        speed={0.014}
        seed={11}
      />
      <CellField
        theme={theme}
        time={time}
        count={70}
        radiusMin={4}
        radiusMax={13}
        size={0.045}
        speed={-0.009}
        seed={23}
      />
      <Heart
        theme={theme}
        time={time}
        active={selected === "ascula"}
        onSelect={() => onSelect("ascula")}
      />
      {nerves.map((def, i) => (
        <NervePath
          key={i}
          def={def}
          theme={theme}
          time={time}
          onSelect={() => onSelect("agentos")}
        />
      ))}
      <Cortex
        theme={theme}
        time={time}
        active={selected === "resume"}
        onSelect={() => onSelect("resume")}
      />
    </group>
  );
}
