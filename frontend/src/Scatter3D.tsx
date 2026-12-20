import { Canvas } from "@react-three/fiber";
import { Html, OrbitControls } from "@react-three/drei";
import type { Evaluation, Objective } from "./types";
export default function Scatter3D({
  rows,
  objectives,
  onSelect,
}: {
  rows: Evaluation[];
  objectives: Objective[];
  onSelect: (id: number) => void;
}) {
  const limits = objectives.slice(0, 3).map((o) => {
    const values = rows.map((e) => e.objectives[o.id]);
    return [Math.min(...values), Math.max(...values)];
  });
  const position = (e: Evaluation) =>
    objectives
      .slice(0, 3)
      .map(
        (o, i) =>
          -2 +
          (4 * (e.objectives[o.id] - limits[i][0])) /
            (limits[i][1] - limits[i][0] || 1),
      ) as [number, number, number];
  return (
    <div
      style={{ height: 300 }}
      aria-label="Three dimensional objective scatter"
    >
      <Canvas camera={{ position: [6, 5, 6], fov: 45 }} dpr={[1, 1.5]}>
        <ambientLight intensity={2} />
        <axesHelper args={[3]} />
        {rows.slice(-2000).map((e) => (
          <mesh
            key={e.id}
            position={position(e)}
            onClick={() => onSelect(e.id)}
          >
            <sphereGeometry args={[0.045, 8, 8]} />
            <meshBasicMaterial color={e.feasible ? "#43d1d4" : "#e6ae5c"} />
          </mesh>
        ))}
        {objectives.slice(0, 3).map((o, i) => (
          <Html
            key={o.id}
            position={i === 0 ? [3, 0, 0] : i === 1 ? [0, 3, 0] : [0, 0, 3]}
          >
            <span
              style={{ fontSize: 9, color: "#a3c5d4", whiteSpace: "nowrap" }}
            >
              {o.id} [{o.unit}] {o.direction}imize
            </span>
          </Html>
        ))}
        <OrbitControls makeDefault />
      </Canvas>
    </div>
  );
}
