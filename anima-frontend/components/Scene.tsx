"use client";

import { MutableRefObject, useEffect, useRef } from "react";
import * as THREE from "three";
import { Canvas, useFrame, useThree } from "@react-three/fiber";
import { OrbitControls } from "@react-three/drei";
import World, { DAY, NIGHT } from "@/components/world";
import { CAMERA_VIEWS, ModuleId } from "@/lib/modules";

export interface SceneTheme {
  bg: string;
}

function Clock({ time, speed }: { time: MutableRefObject<number>; speed: number }) {
  useFrame((_, dt) => {
    time.current += Math.min(dt, 0.05) * speed;
  });
  return null;
}

interface ControlsLike {
  target: THREE.Vector3;
  enabled: boolean;
  update: () => void;
}

function CameraRig({ selected }: { selected: ModuleId | null }) {
  const camera = useThree((s) => s.camera);
  const controls = useThree((s) => s.controls) as unknown as ControlsLike | null;
  const flying = useRef(false);
  const goal = useRef<{ pos: THREE.Vector3; target: THREE.Vector3 }>({
    pos: new THREE.Vector3(...CAMERA_VIEWS.overview.pos),
    target: new THREE.Vector3(...CAMERA_VIEWS.overview.target),
  });

  useEffect(() => {
    const view = CAMERA_VIEWS[selected ?? "overview"];
    goal.current = {
      pos: new THREE.Vector3(...view.pos),
      target: new THREE.Vector3(...view.target),
    };
    flying.current = true;
    if (controls) controls.enabled = false;
  }, [selected, controls]);

  useFrame((_, dt) => {
    if (!flying.current || !controls) return;
    const k = 1 - Math.exp(-3.4 * Math.min(dt, 0.05));
    camera.position.lerp(goal.current.pos, k);
    controls.target.lerp(goal.current.target, k);
    controls.update();
    if (camera.position.distanceTo(goal.current.pos) < 0.06) {
      flying.current = false;
      controls.enabled = true;
    }
  });

  return null;
}

export default function Scene({
  selected,
  night,
  speed,
  onSelect,
}: {
  selected: ModuleId | null;
  night: boolean;
  speed: number;
  onSelect: (id: ModuleId | null) => void;
}) {
  const time = useRef(0);
  const theme = night ? NIGHT : DAY;

  return (
    <Canvas
      dpr={[1, 1.75]}
      camera={{ position: CAMERA_VIEWS.overview.pos, fov: 42, near: 0.1, far: 80 }}
      gl={{ antialias: true, alpha: false, powerPreference: "high-performance" }}
      style={{ position: "fixed", inset: 0, zIndex: 0 }}
    >
      <color attach="background" args={[theme.bg]} />
      <fog attach="fog" args={[theme.bg, theme.fogNear, theme.fogFar]} />
      <Clock time={time} speed={speed} />
      <ambientLight intensity={theme.ambient} />
      <pointLight
        position={[2.6, 0.8, 3]}
        intensity={theme.keyLight}
        distance={28}
        decay={2}
        color={theme.heartEmissive}
      />
      <directionalLight position={[-6, 4, 6]} intensity={0.4} color={theme.nerve} />
      <World theme={theme} time={time} selected={selected} onSelect={onSelect} />
      <CameraRig selected={selected} />
      <OrbitControls
        makeDefault
        enablePan={false}
        enableDamping
        dampingFactor={0.08}
        rotateSpeed={0.45}
        minDistance={4.5}
        maxDistance={24}
        autoRotate={!selected}
        autoRotateSpeed={0.25}
      />
    </Canvas>
  );
}
