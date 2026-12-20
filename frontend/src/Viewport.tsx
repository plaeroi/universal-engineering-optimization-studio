import { Suspense, useRef, useState } from "react";
import { Canvas } from "@react-three/fiber";
import { OrbitControls, Grid } from "@react-three/drei";
import type { OrbitControls as OrbitType } from "three-stdlib";
import { RotateCcw, Maximize2, Box } from "lucide-react";

function Geometry({
  model,
  x,
  ghost = false,
}: {
  model: string;
  x: Record<string, number | string | boolean>;
  ghost?: boolean;
}) {
  const color = ghost ? "#f2b95d" : "#47c8de";
  const material = (
    <meshStandardMaterial
      color={color}
      metalness={0.45}
      roughness={0.4}
      transparent
      opacity={ghost ? 0.25 : 1}
      wireframe={ghost}
    />
  );
  const number = (key: string, fallback: number) =>
    typeof x[key] === "number" ? (x[key] as number) : fallback;
  if (model === "wing") {
    const s = number("area", 20),
      ar = number("aspect_ratio", 8),
      span = Math.sqrt(s * ar) / 4,
      chord = Math.sqrt(s / ar) / 4;
    return (
      <group position={[0, 0.6, 0]}>
        <mesh>
          {material}
          <boxGeometry args={[span, 0.045, chord]} />
        </mesh>
        <mesh rotation={[0, 0, 0.1]} position={[0, 0.02, 0]}>
          {material}
          <boxGeometry args={[0.12, 0.12, chord * 2]} />
        </mesh>
      </group>
    );
  }
  if (model === "beam")
    return (
      <mesh position={[0, 0.5, 0]}>
        {material}
        <boxGeometry
          args={[4, number("height", 0.1) * 8, number("width", 0.05) * 8]}
        />
      </mesh>
    );
  if (model === "thermal") {
    const side = Math.sqrt(number("area", 0.1)) * 6;
    return (
      <group position={[0, 0.15, 0]}>
        <mesh>
          {material}
          <boxGeometry args={[side, number("thickness", 0.01) * 10, side]} />
        </mesh>
        {Array.from({ length: 8 }, (_, i) => (
          <mesh key={i} position={[-side / 2 + (i * side) / 7, 0.45, 0]}>
            {material}
            <boxGeometry args={[0.035, 0.8, side]} />
          </mesh>
        ))}
      </group>
    );
  }
  if (model === "electrical")
    return (
      <group position={[0, 0.5, 0]}>
        <mesh position={[-0.8, 0, 0]}>
          {material}
          <boxGeometry args={[1, 0.4, 0.4]} />
        </mesh>
        <mesh position={[0.8, 0, 0]}>
          {material}
          <boxGeometry
            args={[0.1, number("capacitance", 1e-6) * 1e5 + 0.5, 0.7]}
          />
        </mesh>
        <mesh position={[1, 0, 0]}>
          {material}
          <boxGeometry
            args={[0.1, number("capacitance", 1e-6) * 1e5 + 0.5, 0.7]}
          />
        </mesh>
        <mesh>
          {material}
          <boxGeometry args={[3, 0.025, 0.025]} />
        </mesh>
      </group>
    );
  const values = Object.values(x).filter(
    (v) => typeof v === "number",
  ) as number[];
  return (
    <mesh position={[0, 0.6, 0]} rotation={[0.2, 0.3, 0]}>
      {material}
      <boxGeometry
        args={[
          0.7 + Math.abs(values[0] ?? 0) / 3,
          0.7 + Math.abs(values[1] ?? 0) / 3,
          0.7,
        ]}
      />
    </mesh>
  );
}
export function Viewport({
  model,
  x,
  comparison,
}: {
  model: string;
  x: Record<string, number | string | boolean>;
  comparison?: Record<string, number | string | boolean>;
}) {
  const orbit = useRef<OrbitType>(null);
  const [expanded, setExpanded] = useState(false);
  const webgl =
    typeof window !== "undefined" && "WebGLRenderingContext" in window;
  return (
    <section className={`panel viewport ${expanded ? "expanded" : ""}`}>
      <div className="panel-title">
        <h3>
          <Box size={16} />
          Design viewport
        </h3>
        <div>
          <button
            aria-label="Reset camera"
            className="icon-button"
            onClick={() => orbit.current?.reset()}
          >
            <RotateCcw size={15} />
          </button>
          <button
            aria-label="Expand viewport"
            className="icon-button"
            onClick={() => setExpanded(!expanded)}
          >
            <Maximize2 size={15} />
          </button>
        </div>
      </div>
      <div className="canvas-wrap">
        {webgl ? (
          <Canvas camera={{ position: [4, 3, 5], fov: 40 }} dpr={[1, 1.5]}>
            <color attach="background" args={["#0e1723"]} />
            <ambientLight intensity={0.8} />
            <directionalLight position={[4, 6, 3]} intensity={3} />
            <Suspense fallback={null}>
              <Geometry model={model} x={x} />
              {comparison && <Geometry model={model} x={comparison} ghost />}
              <Grid
                infiniteGrid
                fadeDistance={20}
                sectionColor="#294151"
                cellColor="#1a2b3c"
                cellSize={0.5}
                sectionSize={2}
              />
            </Suspense>
            <OrbitControls ref={orbit} makeDefault enableDamping />
          </Canvas>
        ) : (
          <div className="empty">
            <Box />
            WebGL unavailable. Numerical candidate values remain available.
          </div>
        )}
      </div>
      <div className="viewport-caption">
        <span>
          <i className="cyan-dot" /> {model} · variable-driven schematic
        </span>
        <span>ORBIT / PAN / ZOOM</span>
      </div>
      <p className="fine">
        Illustrative geometry · not validated CAD or simulated physics
      </p>
    </section>
  );
}
