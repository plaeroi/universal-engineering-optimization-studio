import { useEffect, useRef, useState } from "react";
import {
  ResponsiveContainer,
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  BarChart,
  Bar,
} from "recharts";
import { api } from "./services";
import type { Evaluation, Problem } from "./types";

export function Hypervolume({ sid, p }: { sid: string; p: Problem }) {
  const [reference, setReference] = useState(""),
    [result, setResult] = useState<{
      value: number;
      reference_original: number[];
      history: { calls: number; value: number | null; status: string }[];
    } | null>(null),
    [error, setError] = useState("");
  const identity = useRef(sid);
  identity.current = sid;
  useEffect(() => {
    setResult(null);
    setError("");
  }, [sid]);
  if (p.objectives.length !== 2) return null;
  return (
    <section className="panel analysis-panel">
      <div className="panel-title">
        <h3>Hypervolume history</h3>
        <span className="micro">EXPLICIT REFERENCE · 2 OBJECTIVES</span>
      </div>
      <p className="muted">
        Enter an inferior reference point in original units:{" "}
        {p.objectives
          .map((o) => `${o.id} [${o.unit}] ${o.direction}imize`)
          .join(", ")}
        .
      </p>
      <div className="controls">
        <input
          aria-label="Hypervolume reference point"
          placeholder="e.g. [30, 50]"
          value={reference}
          onChange={(e) => setReference(e.target.value)}
        />
        <button
          onClick={async () => {
            const requested = sid;
            try {
              const data = await api<{
                value: number;
                reference_original: number[];
                history: {
                  calls: number;
                  value: number | null;
                  status: string;
                }[];
              }>(
                `/studies/${sid}/hypervolume?history=true&reference=${encodeURIComponent(reference)}`,
              );
              if (identity.current === requested) {
                setResult(data);
                setError("");
              }
            } catch (e) {
              if (identity.current === requested) setError(String(e));
            }
          }}
        >
          Calculate volume
        </button>
      </div>
      {error && (
        <p role="alert" className="error">
          {error}
        </p>
      )}
      {result && (
        <>
          <div className="detail-row">
            <span>
              Hypervolume · reference{" "}
              {JSON.stringify(result.reference_original)}
            </span>
            <strong>{result.value.toPrecision(6)}</strong>
          </div>
          <ResponsiveContainer width="100%" height={200}>
            <LineChart data={result.history}>
              <CartesianGrid stroke="#213447" />
              <XAxis dataKey="calls" stroke="#7693a8" fontSize={10} />
              <YAxis stroke="#7693a8" fontSize={10} />
              <Tooltip />
              <Line
                type="stepAfter"
                dataKey="value"
                stroke="#5dd5d5"
                dot={false}
                isAnimationActive={false}
              />
            </LineChart>
          </ResponsiveContainer>
          <p className="fine">
            Gaps mean the reference does not dominate that earlier front. Up to
            approximately 100 recorded prefixes shown. Volume units are the
            product of the declared objective units.
          </p>
        </>
      )}
    </section>
  );
}
export function VariableDistributions({
  p,
  es,
}: {
  p: Problem;
  es: Evaluation[];
}) {
  const [id, setId] = useState(p.variables[0].id);
  const variable = p.variables.find((v) => v.id === id) ?? p.variables[0];
  if (variable.kind !== "continuous" && variable.kind !== "integer")
    return <p className="fine">Histogram requires a numerical variable.</p>;
  const values = es
    .filter((e) => e.status === "OK")
    .map((e) => Number(e.candidate[variable.id]));
  const low = variable.lower!,
    high = variable.upper!,
    step = (high - low) / 16 || 1;
  const bins = Array.from({ length: 16 }, (_, i) => ({
    center: low + (i + 0.5) * step,
    count: 0,
  }));
  values.forEach(
    (v) =>
      bins[Math.min(15, Math.max(0, Math.floor((v - low) / step)))].count++,
  );
  return (
    <section className="panel analysis-panel">
      <div className="panel-title">
        <h3>Variable distribution</h3>
        <select
          aria-label="Histogram variable"
          value={variable.id}
          onChange={(e) => setId(e.target.value)}
        >
          {p.variables
            .filter((v) => v.kind === "continuous" || v.kind === "integer")
            .map((v) => (
              <option key={v.id} value={v.id}>
                {v.id} [{v.unit}]
              </option>
            ))}
        </select>
      </div>
      <ResponsiveContainer width="100%" height={200}>
        <BarChart data={bins}>
          <CartesianGrid stroke="#213447" />
          <XAxis
            dataKey="center"
            tickFormatter={(v) => Number(v).toPrecision(3)}
            stroke="#7693a8"
            fontSize={10}
          />
          <YAxis stroke="#7693a8" fontSize={10} />
          <Tooltip />
          <Bar dataKey="count" fill="#5dd5d5" />
        </BarChart>
      </ResponsiveContainer>
      <p className="fine">
        {values.length} successfully evaluated designs; count per bin in
        original variable units.
      </p>
    </section>
  );
}
export function Timeline({ sid, state }: { sid: string; state: string }) {
  const [error, setError] = useState("");
  const [rows, setRows] = useState<
    { id: number; at: number; state: string; detail: string | null }[]
  >([]);
  useEffect(() => {
    let current = true;
    setRows([]);
    setError("");
    api<typeof rows>(`/studies/${sid}/events`)
      .then((data) => {
        if (current) setRows(data);
      })
      .catch((e) => {
        if (current) setError(String(e));
      });
    return () => {
      current = false;
    };
  }, [sid, state]);
  return (
    <details className="panel analysis-panel">
      <summary>Study timeline & lifecycle log · {rows.length} events</summary>
      {error && (
        <p role="alert" className="error">
          {error}
        </p>
      )}
      {rows.map((r) => (
        <div className="detail-row" key={r.id}>
          <span>
            {new Date(r.at * 1000).toLocaleTimeString()} · {r.state}
          </span>
          <span>{r.detail ?? "—"}</span>
        </div>
      ))}
    </details>
  );
}
