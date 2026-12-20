import { lazy, Suspense, useState } from "react";
import {
  ResponsiveContainer,
  ScatterChart,
  Scatter,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  LineChart,
  Line,
  BarChart,
  Bar,
  Legend,
} from "recharts";
import type { Convergence, Evaluation, Problem } from "./types";
const cyan = "#43d1d4",
  amber = "#e6ae5c";
const Scatter3D = lazy(() => import("./Scatter3D"));
const axis = {
  stroke: "#6c8096",
  fontSize: 10,
  tickLine: false,
  axisLine: false,
};
export function ParetoChart({
  evaluations,
  front,
  p,
  onSelect,
}: {
  evaluations: Evaluation[];
  front: Evaluation[];
  p: Problem;
  onSelect: (id: number) => void;
}) {
  const [filter, setFilter] = useState("all");
  const [third, setThird] = useState(false);
  const ids = new Set(front.map((e) => e.id));
  const valid = evaluations.filter(
    (e) =>
      e.status === "OK" &&
      (filter === "feasible"
        ? e.feasible
        : filter === "front"
          ? ids.has(e.id)
          : true),
  );
  const o = p.objectives;
  const rows = valid.map((e) => ({
    x: e.objectives[o[0].id],
    y: o[1] ? e.objectives[o[1].id] : e.id,
    z: o[2] ? e.objectives[o[2].id] : undefined,
    id: e.id,
    feasible: e.feasible,
    front: ids.has(e.id),
  }));
  return (
    <section className="panel chart-panel">
      <div className="panel-title">
        <h3>{o.length > 1 ? "Objective trade-offs" : "Objective landscape"}</h3>
        <select
          aria-label="Candidate filter"
          value={filter}
          onChange={(e) => setFilter(e.target.value)}
        >
          <option value="all">All candidates</option>
          <option value="feasible">Feasible only</option>
          <option value="front">Nondominated</option>
        </select>
        {o.length === 3 && (
          <button onClick={() => setThird(!third)}>
            {third ? "2D view" : "3D view"}
          </button>
        )}
      </div>
      {rows.length === 0 ? (
        <div className="empty">Run a study to explore computed candidates.</div>
      ) : (
        <>
          <div className="chart-axis-label">
            {o[1]
              ? `${o[1].id} · ${o[1].unit} · ${o[1].direction}imize`
              : "Evaluation index"}{" "}
            ↑
          </div>
          <ResponsiveContainer width="100%" height={260}>
            <ScatterChart margin={{ top: 15, right: 25, left: 5, bottom: 15 }}>
              <CartesianGrid stroke="#1c2a39" strokeDasharray="3 5" />
              <XAxis {...axis} type="number" dataKey="x" name={o[0].id} />
              <YAxis
                {...axis}
                type="number"
                dataKey="y"
                name={o[1]?.id ?? "evaluation"}
              />
              <Tooltip
                cursor={{ strokeDasharray: "3 3" }}
                contentStyle={{
                  background: "#101d2b",
                  border: "1px solid #2c4050",
                }}
              />
              <Scatter
                name="Dominated / infeasible"
                data={rows.filter((r) => !r.front)}
                fill="#4b6176"
                onClick={(r) => onSelect((r.payload as { id: number }).id)}
              />
              <Scatter
                name="Nondominated feasible"
                data={rows.filter((r) => r.front)}
                fill={cyan}
                onClick={(r) => onSelect((r.payload as { id: number }).id)}
              />
            </ScatterChart>
          </ResponsiveContainer>
          <div className="chart-footer">
            <span>
              <i className="cyan-dot" /> Feasible nondominated
            </span>
            <span>
              {o[0].id} · {o[0].unit} · {o[0].direction}imize →
            </span>
          </div>
          {third && (
            <Suspense
              fallback={<div className="empty">Loading 3D scatter…</div>}
            >
              <Scatter3D rows={valid} objectives={o} onSelect={onSelect} />
            </Suspense>
          )}
        </>
      )}
    </section>
  );
}
export function ConvergenceChart({ rows }: { rows: Convergence[] }) {
  return (
    <section className="panel chart-panel">
      <div className="panel-title">
        <h3>Convergence history</h3>
        <span className="micro">PERSISTED EVALUATIONS</span>
      </div>
      {!rows.length ? (
        <div className="empty">
          Convergence appears after the first evaluation.
        </div>
      ) : (
        <ResponsiveContainer width="100%" height={220}>
          <LineChart
            data={rows}
            margin={{ top: 15, right: 20, bottom: 5, left: 0 }}
          >
            <CartesianGrid stroke="#1c2a39" strokeDasharray="3 5" />
            <XAxis {...axis} dataKey="calls" />
            <YAxis {...axis} yAxisId="objective" />
            <YAxis {...axis} yAxisId="normalized" orientation="right" />
            <Tooltip
              contentStyle={{
                background: "#101d2b",
                border: "1px solid #2c4050",
              }}
            />
            <Line
              name="Best feasible objective"
              yAxisId="objective"
              type="stepAfter"
              dataKey="best"
              stroke={cyan}
              dot={false}
              isAnimationActive={false}
            />
            <Line
              name="Normalized violation"
              yAxisId="normalized"
              dataKey="violation"
              stroke={amber}
              dot={false}
              isAnimationActive={false}
            />
            <Line
              name="Cumulative feasible fraction"
              yAxisId="normalized"
              dataKey="feasible_fraction"
              stroke="#6c92db"
              dot={false}
              strokeDasharray="3 4"
              isAnimationActive={false}
            />
          </LineChart>
        </ResponsiveContainer>
      )}
      <div className="chart-footer">
        <span>Left: objective · Right: violation / cumulative feasibility</span>
        <span>Actual evaluator calls →</span>
      </div>
    </section>
  );
}
export function DesignSpace({
  evaluations,
  p,
}: {
  evaluations: Evaluation[];
  p: Problem;
}) {
  const rows = evaluations
    .filter((e) => e.status === "OK")
    .slice(-1000)
    .map((e) => ({ ...e.candidate, feasible: e.feasible }));
  const dimensions = p.variables.filter(
    (v) => v.kind === "continuous" || v.kind === "integer",
  );
  const xpos = (i: number) =>
    50 + (i * 600) / Math.max(1, dimensions.length - 1);
  return (
    <section className="panel chart-panel">
      <div className="panel-title">
        <h3>Design-space explorer</h3>
        <span className="micro">LATEST {rows.length} CANDIDATES</span>
      </div>
      {!rows.length ? (
        <div className="empty">No evaluated designs yet.</div>
      ) : (
        <svg
          viewBox="0 0 700 300"
          role="img"
          aria-label="Parallel coordinates of design variables"
          style={{ width: "100%", height: 300 }}
        >
          {rows.map((row, i) => (
            <polyline
              key={i}
              fill="none"
              stroke={row.feasible ? cyan : amber}
              strokeWidth="1"
              opacity="0.15"
              points={dimensions
                .map(
                  (v, j) =>
                    `${xpos(j)},${260 - (220 * (Number((row as Record<string, unknown>)[v.id]) - v.lower!)) / (v.upper! - v.lower! || 1)}`,
                )
                .join(" ")}
            />
          ))}
          {dimensions.map((v, i) => (
            <g key={v.id}>
              <line
                x1={xpos(i)}
                x2={xpos(i)}
                y1={40}
                y2={260}
                stroke="#627b91"
              />
              <text
                x={xpos(i)}
                y={22}
                fill="#a9bdcf"
                fontSize="9"
                textAnchor="middle"
              >
                {v.id} [{v.unit}]
              </text>
              <text
                x={xpos(i)}
                y={283}
                fill="#6e8ca3"
                fontSize="8"
                textAnchor="middle"
              >
                {v.lower} → {v.upper}
              </text>
            </g>
          ))}
        </svg>
      )}
      <p className="fine">
        Parallel coordinates use original engineering variables and units.
        Latest 1000 designs shown.
      </p>
    </section>
  );
}
export function SensitivityChart({
  data,
}: {
  data: Record<string, Record<string, number | null>>;
}) {
  const rows = Object.entries(data).map(([variable, values]) => ({
    variable,
    ...values,
  }));
  const keys = Object.keys(rows[0] ?? {}).filter((k) => k !== "variable");
  return (
    <ResponsiveContainer width="100%" height={260}>
      <BarChart data={rows}>
        <CartesianGrid stroke="#1c2a39" />
        <XAxis {...axis} dataKey="variable" />
        <YAxis {...axis} />
        <Tooltip />
        <Legend />
        {keys.map((k, i) => (
          <Bar key={k} dataKey={k} fill={i ? amber : cyan} />
        ))}
      </BarChart>
    </ResponsiveContainer>
  );
}

export function RobustnessCharts({
  data,
  nominal,
}: {
  data: Record<string, unknown>;
  nominal: Record<string, number>;
}) {
  const objectives = data.objectives as Record<
    string,
    {
      mean: number;
      std: number;
      quantiles: number[];
      values: number[];
      observed_worst: number;
    }
  >;
  return (
    <>
      {Object.entries(objectives)
        .filter(([, s]) => s.values?.length)
        .map(([id, s]) => {
          const lo = Math.min(...s.values),
            hi = Math.max(...s.values),
            width = (hi - lo) / 16 || 1;
          const bins = Array.from({ length: 16 }, (_, i) => ({
            value: lo + (i + 0.5) * width,
            count: 0,
          }));
          s.values.forEach(
            (v) => bins[Math.min(15, Math.floor((v - lo) / width))].count++,
          );
          return (
            <div key={id} className="distribution">
              <div className="subheading">
                <h3>{id} · Monte Carlo distribution</h3>
                <span>{s.values.length} SAMPLES</span>
              </div>
              <div className="detail-row">
                <span>Nominal {nominal[id]?.toPrecision(5)}</span>
                <span>
                  Mean {s.mean.toPrecision(5)} ± SD {s.std.toPrecision(4)}
                </span>
              </div>
              <ResponsiveContainer width="100%" height={200}>
                <BarChart data={bins}>
                  <CartesianGrid stroke="#1c2a39" />
                  <XAxis
                    {...axis}
                    dataKey="value"
                    tickFormatter={(v) => Number(v).toPrecision(3)}
                  />
                  <YAxis {...axis} />
                  <Tooltip />
                  <Bar dataKey="count" fill={cyan} />
                </BarChart>
              </ResponsiveContainer>
              <div className="detail-row">
                <span>P05 / P50 / P95</span>
                <span>
                  {s.quantiles.map((v) => v.toPrecision(4)).join(" / ")}
                </span>
              </div>
              <p className="fine">
                Worst observed: {s.observed_worst.toPrecision(5)}. Sampling does
                not guarantee a global worst case.
              </p>
            </div>
          );
        })}
    </>
  );
}

export function ResponsePlots({
  data,
  p,
}: {
  data: Record<
    string,
    { variable_value: number; objectives: Record<string, number> }[]
  >;
  p: Problem;
}) {
  return (
    <div className="response-plots">
      {Object.entries(data).map(([id, rows]) => (
        <div key={id}>
          <div className="subheading">
            <h3>{id} · local response samples</h3>
          </div>
          {p.objectives.map((o) => (
            <div key={o.id}>
              <p className="fine">
                {o.id} [{o.unit}] versus {id} [
                {p.variables.find((v) => v.id === id)?.unit}]
              </p>
              <ResponsiveContainer width="100%" height={150}>
                <LineChart
                  data={rows.map((r) => ({
                    x: r.variable_value,
                    y: r.objectives[o.id],
                  }))}
                >
                  <CartesianGrid stroke="#213447" />
                  <XAxis
                    {...axis}
                    dataKey="x"
                    type="number"
                    domain={["dataMin", "dataMax"]}
                    tickFormatter={(v) => Number(v).toPrecision(4)}
                  />
                  <YAxis
                    {...axis}
                    domain={["dataMin", "dataMax"]}
                    tickFormatter={(v) => Number(v).toPrecision(4)}
                  />
                  <Tooltip />
                  <Line dataKey="y" stroke={cyan} isAnimationActive={false} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          ))}
        </div>
      ))}
      <p className="fine">
        Only the actual baseline and finite-difference perturbations are
        plotted. Connecting segments guide the eye; they do not represent extra
        model evaluations.
      </p>
    </div>
  );
}
export function ScatterMatrix({ p, es }: { p: Problem; es: Evaluation[] }) {
  const vs = p.variables
      .filter((v) => v.kind === "continuous" || v.kind === "integer")
      .slice(0, 4),
    pairs = vs.flatMap((a, i) => vs.slice(i + 1).map((b) => [a, b]));
  const rows = es.filter((e) => e.status === "OK").slice(-500);
  return (
    <section className="panel analysis-panel">
      <div className="panel-title">
        <h3>Variable scatter matrix</h3>
        <span className="micro">LATEST 500 · UP TO 4 VARIABLES</span>
      </div>
      <div className="scatter-matrix">
        {pairs.map(([a, b]) => (
          <div key={a.id + b.id}>
            <p className="fine">
              {b.id} [{b.unit}] ↑ · {a.id} [{a.unit}] →
            </p>
            <ResponsiveContainer width="100%" height={180}>
              <ScatterChart>
                <CartesianGrid stroke="#213447" />
                <XAxis {...axis} dataKey={a.id} type="number" />
                <YAxis {...axis} dataKey={b.id} type="number" />
                <Tooltip />
                <Scatter
                  data={rows.map((e) => e.candidate)}
                  fill={cyan}
                  isAnimationActive={false}
                />
              </ScatterChart>
            </ResponsiveContainer>
          </div>
        ))}
      </div>
    </section>
  );
}
