import { useState } from "react";
import { ArrowRight, SlidersHorizontal, Plus } from "lucide-react";
import type { Problem } from "./types";

export function validateProblem(p: Problem): string {
  if (!p.name.trim()) return "Give your study a name.";
  if (!Number.isInteger(p.budget) || p.budget < 1 || p.budget > 100000)
    return "Evaluation budget must be an integer between 1 and 100000.";
  if (!Number.isInteger(p.seed) || p.seed < 0 || p.seed > 4294967295)
    return "Random seed must be an unsigned 32-bit integer.";
  if (
    !Number.isInteger(p.algorithm.population) ||
    p.algorithm.population < 4 ||
    p.algorithm.population > 500
  )
    return "Population must be an integer between 4 and 500.";
  if (!Number.isFinite(p.termination.seconds) || p.termination.seconds <= 0)
    return "Time budget must be positive.";
  if (
    p.constraints.some(
      (c) =>
        !Number.isFinite(c.tolerance) ||
        c.tolerance < 0 ||
        !Number.isFinite(c.scale) ||
        c.scale <= 0,
    )
  )
    return "Constraint tolerances must be nonnegative and scales positive.";
  if (
    p.robust &&
    (!Number.isInteger(p.robust.samples) ||
      p.robust.samples < 2 ||
      p.budget < p.robust.samples)
  )
    return "The budget must cover at least one complete robust candidate (2 or more samples).";
  for (const v of p.variables) {
    if (v.kind === "continuous" || v.kind === "integer") {
      if (
        v.lower === null ||
        v.upper === null ||
        !Number.isFinite(v.lower) ||
        !Number.isFinite(v.upper) ||
        v.lower > v.upper
      )
        return `${v.id}: lower and upper bounds must be finite and ordered.`;
      if (
        typeof v.initial !== "number" ||
        !Number.isFinite(v.initial) ||
        v.initial < v.lower ||
        v.initial > v.upper
      )
        return `${v.id}: initial value must lie inside bounds.`;
      if (
        v.kind === "integer" &&
        ![v.lower, v.upper, v.initial].every(Number.isInteger)
      )
        return `${v.id}: integer bounds and initial value required.`;
    }
  }
  return "";
}
export function Builder({
  problem,
  onSave,
  busy,
  parameters = [],
}: {
  problem: Problem;
  onSave: (p: Problem) => void;
  busy: boolean;
  parameters?: string[];
}) {
  const [p, setP] = useState<Problem>(() => structuredClone(problem));
  const [attempted, setAttempted] = useState(false);
  const error = validateProblem(p);
  function variable(i: number, key: string, value: unknown) {
    setP((old) => ({
      ...old,
      variables: old.variables.map((v, j) =>
        j === i ? { ...v, [key]: value } : v,
      ),
    }));
  }
  const algorithms =
    p.objectives.length > 1
      ? ["nsga2", "random"]
      : ["random", "slsqp", "lbfgsb", "trust-constr", "de", "ga"];
  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        setAttempted(true);
        if (!error) onSave(p);
      }}
      className="builder"
    >
      <div className="section-heading">
        <div>
          <span className="eyebrow">STUDY SETUP</span>
          <h2>Define the design space</h2>
        </div>
        <SlidersHorizontal size={20} />
      </div>
      <p className="muted">
        Registered analytical model · {p.evaluator} · schema {p.schema_version}
      </p>
      <label>
        Study name
        <input
          value={p.name}
          onChange={(e) => setP({ ...p, name: e.target.value })}
          maxLength={200}
        />
      </label>
      <div className="subheading">
        <h3>Design variables</h3>
        <span>{p.variables.length} PARAMETERS</span>
      </div>
      <div className="variable-editor">
        <div className="editor-head">
          <span>VARIABLE / UNIT</span>
          <span>LOWER</span>
          <span>UPPER</span>
          <span>INITIAL</span>
        </div>
        {p.variables.map((v, i) => (
          <div className="editor-row" key={v.id}>
            <label title={v.description}>
              {v.id}
              <input
                aria-label={`${v.id} unit`}
                value={v.unit}
                onChange={(e) => variable(i, "unit", e.target.value)}
              />
            </label>
            <input
              aria-label={`${v.id} lower bound`}
              disabled={v.kind === "categorical" || v.kind === "boolean"}
              type="number"
              step="any"
              value={v.lower ?? ""}
              onChange={(e) =>
                variable(
                  i,
                  "lower",
                  e.target.value === "" ? null : Number(e.target.value),
                )
              }
            />
            <input
              aria-label={`${v.id} upper bound`}
              disabled={v.kind === "categorical" || v.kind === "boolean"}
              type="number"
              step="any"
              value={v.upper ?? ""}
              onChange={(e) =>
                variable(
                  i,
                  "upper",
                  e.target.value === "" ? null : Number(e.target.value),
                )
              }
            />
            {v.kind === "categorical" ? (
              <select
                aria-label={`${v.id} initial value`}
                value={String(v.initial)}
                onChange={(e) => variable(i, "initial", e.target.value)}
              >
                {v.categories.map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </select>
            ) : v.kind === "boolean" ? (
              <select
                aria-label={`${v.id} initial value`}
                value={String(v.initial)}
                onChange={(e) =>
                  variable(i, "initial", e.target.value === "true")
                }
              >
                <option value="true">True</option>
                <option value="false">False</option>
              </select>
            ) : (
              <input
                aria-label={`${v.id} initial value`}
                type="number"
                step="any"
                value={String(v.initial)}
                onChange={(e) => variable(i, "initial", Number(e.target.value))}
              />
            )}
          </div>
        ))}
      </div>
      <div className="subheading">
        <h3>Objectives</h3>
        <span>
          {p.objectives.length > 1 ? "MULTI-OBJECTIVE" : "SINGLE OBJECTIVE"}
        </span>
      </div>
      {p.objectives.map((o, i) => (
        <div className="objective-row" key={o.id}>
          <span className="cyan-dot" />
          <strong>{o.id}</strong>
          <span className="muted">{o.unit}</span>
          <select
            aria-label={`${o.id} direction`}
            value={o.direction}
            onChange={(e) =>
              setP({
                ...p,
                objectives: p.objectives.map((v, j) =>
                  i === j
                    ? { ...v, direction: e.target.value as "min" | "max" }
                    : v,
                ),
              })
            }
          >
            <option value="min">Minimize ↓</option>
            <option value="max">Maximize ↑</option>
          </select>
        </div>
      ))}
      {p.constraints.length > 0 && (
        <>
          <div className="subheading">
            <h3>Constraints</h3>
            <span>RESIDUAL ≤ TOLERANCE</span>
          </div>
          {p.constraints.map((c, i) => (
            <div className="constraint-row" key={c.id}>
              <strong>
                {c.id} <small>{c.unit}</small>
              </strong>
              <label>
                Tolerance
                <input
                  type="number"
                  step="any"
                  min="0"
                  value={c.tolerance}
                  onChange={(e) =>
                    setP({
                      ...p,
                      constraints: p.constraints.map((v, j) =>
                        i === j
                          ? { ...v, tolerance: Number(e.target.value) }
                          : v,
                      ),
                    })
                  }
                />
              </label>
              <label>
                Scale
                <input
                  type="number"
                  step="any"
                  min="0"
                  value={c.scale}
                  onChange={(e) =>
                    setP({
                      ...p,
                      constraints: p.constraints.map((v, j) =>
                        i === j ? { ...v, scale: Number(e.target.value) } : v,
                      ),
                    })
                  }
                />
              </label>
            </div>
          ))}
        </>
      )}
      <div className="subheading">
        <h3>Optimization</h3>
        <span>REPRODUCIBLE BY DESIGN</span>
      </div>
      <label>
        Algorithm
        <select
          aria-label="Algorithm"
          value={p.algorithm.name}
          onChange={(e) =>
            setP({ ...p, algorithm: { ...p.algorithm, name: e.target.value } })
          }
        >
          {algorithms
            .filter(
              (a) =>
                !(a === "lbfgsb" && p.constraints.length) &&
                !(p.robust && ["slsqp", "lbfgsb", "trust-constr"].includes(a)),
            )
            .map((a) => (
              <option key={a} value={a}>
                {
                  (
                    {
                      random: "Seeded random search",
                      nsga2: "NSGA-II · Pareto evolution",
                      de: "Differential evolution",
                      ga: "Genetic algorithm",
                      slsqp: "SLSQP · constrained local",
                      lbfgsb: "L-BFGS-B · local",
                      "trust-constr": "Trust-constr · local",
                    } as Record<string, string>
                  )[a]
                }
              </option>
            ))}
        </select>
      </label>
      <div className="form-grid">
        <label>
          Evaluation budget
          <input
            aria-label="Evaluation budget"
            type="number"
            min="1"
            max="100000"
            value={p.budget}
            onChange={(e) => setP({ ...p, budget: Number(e.target.value) })}
          />
        </label>
        <label>
          Random seed
          <input
            aria-label="Random seed"
            type="number"
            value={p.seed}
            onChange={(e) => setP({ ...p, seed: Number(e.target.value) })}
          />
        </label>
        <label>
          Population
          <input
            type="number"
            min="4"
            max="500"
            value={p.algorithm.population}
            onChange={(e) =>
              setP({
                ...p,
                algorithm: {
                  ...p.algorithm,
                  population: Number(e.target.value),
                },
              })
            }
          />
        </label>
        <label>
          Time budget (s)
          <input
            type="number"
            min="1"
            value={p.termination.seconds}
            onChange={(e) =>
              setP({
                ...p,
                termination: {
                  ...p.termination,
                  seconds: Number(e.target.value),
                },
              })
            }
          />
        </label>
      </div>
      {parameters.length > 0 && (
        <details className="robust-config">
          <summary>Uncertainty & robust optimization</summary>
          <label className="checkbox-label">
            <input
              type="checkbox"
              checked={p.robust !== null}
              onChange={(e) => {
                const means: Record<string, number> = {
                  load: 1000,
                  density: 1.225,
                  heat: 100,
                  voltage: 5,
                };
                const id = parameters[0],
                  mean = means[id] ?? 1;
                setP({
                  ...p,
                  algorithm: {
                    ...p.algorithm,
                    name: p.objectives.length > 1 ? "nsga2" : "ga",
                  },
                  robust: e.target.checked
                    ? {
                        parameters: [
                          {
                            id,
                            distribution: "uniform",
                            low: mean * 0.9,
                            high: mean * 1.1,
                          },
                        ],
                        samples: 16,
                        seed: p.seed,
                        formulation: "mean_std",
                        risk: 1,
                        probability: 0.95,
                      }
                    : null,
                });
              }}
            />
            Optimize under uncertainty
          </label>
          {p.robust && (
            <>
              <p className="fine">
                Common random numbers · one independent environmental parameter
                · physical calls consume the study budget.
              </p>
              <div className="form-grid">
                <label>
                  Robust formulation
                  <select
                    aria-label="Robust formulation"
                    value={p.robust.formulation}
                    onChange={(e) =>
                      setP({
                        ...p,
                        robust: {
                          ...p.robust!,
                          formulation: e.target.value as
                            "mean" | "mean_std" | "observed_worst",
                        },
                      })
                    }
                  >
                    <option value="mean">Expected objective</option>
                    <option value="mean_std">
                      Mean + risk × standard deviation
                    </option>
                    <option value="observed_worst">
                      Worst observed sample
                    </option>
                  </select>
                </label>
                <label>
                  Samples per candidate
                  <input
                    aria-label="Samples per candidate"
                    type="number"
                    min="2"
                    max="10000"
                    value={p.robust.samples}
                    onChange={(e) =>
                      setP({
                        ...p,
                        robust: {
                          ...p.robust!,
                          samples: Number(e.target.value),
                        },
                      })
                    }
                  />
                </label>
                <label>
                  {parameters[0]} lower
                  <input
                    type="number"
                    step="any"
                    value={p.robust.parameters[0].low}
                    onChange={(e) =>
                      setP({
                        ...p,
                        robust: {
                          ...p.robust!,
                          parameters: [
                            {
                              ...p.robust!.parameters[0],
                              low: Number(e.target.value),
                            },
                          ],
                        },
                      })
                    }
                  />
                </label>
                <label>
                  {parameters[0]} upper
                  <input
                    type="number"
                    step="any"
                    value={p.robust.parameters[0].high}
                    onChange={(e) =>
                      setP({
                        ...p,
                        robust: {
                          ...p.robust!,
                          parameters: [
                            {
                              ...p.robust!.parameters[0],
                              high: Number(e.target.value),
                            },
                          ],
                        },
                      })
                    }
                  />
                </label>
                <label>
                  Risk weight
                  <input
                    type="number"
                    step="any"
                    min="0"
                    value={p.robust.risk}
                    onChange={(e) =>
                      setP({
                        ...p,
                        robust: { ...p.robust!, risk: Number(e.target.value) },
                      })
                    }
                  />
                </label>
                <label>
                  Joint success probability
                  <input
                    type="number"
                    step=".01"
                    min=".01"
                    max="1"
                    value={p.robust.probability}
                    onChange={(e) =>
                      setP({
                        ...p,
                        robust: {
                          ...p.robust!,
                          probability: Number(e.target.value),
                        },
                      })
                    }
                  />
                </label>
              </div>
              <p className="fine">
                Empirical chance estimate, not a guaranteed probability. Uniform
                uncertainty defaults are illustrative.
              </p>
            </>
          )}
        </details>
      )}
      {attempted && error && (
        <p role="alert" className="error">
          {error}
        </p>
      )}
      <button className="primary wide" disabled={busy} type="submit">
        <Plus size={16} />
        Create study
        <ArrowRight size={16} />
      </button>
      <p className="fine">
        Models are analytical approximations. Feasibility does not establish
        physical validation.
      </p>
    </form>
  );
}
