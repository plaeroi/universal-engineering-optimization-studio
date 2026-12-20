import {
  lazy,
  Suspense,
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import {
  Activity,
  ArrowDownToLine,
  ArrowRight,
  Atom,
  BarChart3,
  Box,
  Check,
  ChevronDown,
  ChevronRight,
  CircleHelp,
  FlaskConical,
  GitBranch,
  Layers3,
  LayoutDashboard,
  Pause,
  Play,
  Plus,
  Search,
  Settings2,
  ShieldCheck,
  Square,
  Target,
  Terminal,
  TrendingUp,
  X,
} from "lucide-react";
import { Builder } from "./Builder";
import {
  ConvergenceChart,
  DesignSpace,
  ParetoChart,
  RobustnessCharts,
  SensitivityChart,
} from "./Charts";
import { api, exportUrl } from "./services";
import { useStudio } from "./store";
import { Hypervolume, VariableDistributions, Timeline } from "./StudyTools";
import { prefixFront } from "./science";
import { ResponsePlots, ScatterMatrix } from "./Charts";
import type {
  Convergence,
  Evaluation,
  Evaluator,
  Problem,
  Study,
} from "./types";
const Viewport = lazy(() =>
  import("./Viewport").then((m) => ({ default: m.Viewport })),
);
const fmt = (n: number | undefined) =>
  n === undefined
    ? "—"
    : Number.isInteger(n)
      ? n.toLocaleString()
      : Math.abs(n) < 0.001 || Math.abs(n) > 100000
        ? n.toExponential(3)
        : n.toFixed(4);
const tabs = [
  ["overview", "Workspace", LayoutDashboard],
  ["pareto", "Pareto explorer", GitBranch],
  ["convergence", "Convergence", TrendingUp],
  ["design", "Design space", Box],
  ["sensitivity", "Sensitivity", Activity],
  ["robustness", "Robustness", ShieldCheck],
] as const;

export default function App() {
  const [catalog, setCatalog] = useState<Evaluator[]>([]),
    [studies, setStudies] = useState<Study[]>([]),
    [sid, setSid] = useState<string | null>(null);
  const [evals, setEvals] = useState<Evaluation[]>([]),
    [front, setFront] = useState<Evaluation[]>([]),
    [history, setHistory] = useState<Convergence[]>([]);
  const [builder, setBuilder] = useState(false),
    [model, setModel] = useState("beam"),
    [busy, setBusy] = useState(false),
    [error, setError] = useState(""),
    [search, setSearch] = useState("");
  const [analysis, setAnalysis] = useState<Record<string, unknown> | null>(
      null,
    ),
    [mc, setMc] = useState<Record<string, unknown> | null>(null),
    [samples, setSamples] = useState(128),
    [spread, setSpread] = useState(10);
  const { view, setView, selected, select, comparison, compare } = useStudio();
  const [playhead, setPlayhead] = useState(0),
    [playing, setPlaying] = useState(false);
  const visible = useMemo(
    () => (playhead ? evals.slice(0, playhead) : evals),
    [evals, playhead],
  );
  const visibleFront = useMemo(
    () => (playhead ? prefixFront(visible) : front),
    [visible, front, playhead],
  );
  useEffect(() => {
    setPlayhead(0);
    setPlaying(false);
  }, [sid]);
  useEffect(() => {
    if (!playing) return;
    const timer = setTimeout(() => {
      if (playhead >= evals.length) setPlaying(false);
      else
        setPlayhead(
          Math.min(
            evals.length,
            playhead + Math.max(1, Math.floor(evals.length / 60)),
          ),
        );
    }, 150);
    return () => clearTimeout(timer);
  }, [playing, playhead, evals.length]);
  const study = studies.find((s) => s.id === sid),
    p = study?.problem ?? catalog.find((e) => e.id === model)?.template;
  const chosen =
      evals.find((e) => e.id === selected) ??
      evals.find((e) => e.feasible) ??
      evals[0],
    against = evals.find((e) => e.id === comparison);
  const currentEvaluator = catalog.find((e) => e.id === p?.evaluator);
  const currentSid = useRef(sid);
  currentSid.current = sid;
  const requestSequence = useRef(0);
  const analysisIdentity = useRef("");
  analysisIdentity.current = `${sid}:${chosen?.id}`;
  const refresh = useCallback(async () => {
    const request = ++requestSequence.current;
    const all = await api<Study[]>("/studies");
    if (currentSid.current !== sid || request !== requestSequence.current)
      return;
    setStudies(all);
    if (sid) {
      const [es, ps, hs] = await Promise.all([
        api<Evaluation[]>(`/studies/${sid}/evaluations?limit=10000`),
        api<Evaluation[]>(`/studies/${sid}/pareto`),
        api<Convergence[]>(`/studies/${sid}/convergence`),
      ]);
      if (currentSid.current !== sid || request !== requestSequence.current)
        return;
      setEvals(es);
      setFront(ps);
      setHistory(hs);
    }
  }, [sid]);
  useEffect(() => {
    api<Evaluator[]>("/evaluators")
      .then(setCatalog)
      .catch((e) => setError(e.message));
  }, []);
  useEffect(() => {
    let live = true;
    let timer: ReturnType<typeof setTimeout>;
    const poll = async () => {
      try {
        if (live) await refresh();
      } catch (e) {
        if (live) setError(String(e));
      } finally {
        if (live) timer = setTimeout(poll, 1500);
      }
    };
    void poll();
    return () => {
      live = false;
      clearTimeout(timer);
    };
  }, [refresh]);
  useEffect(() => {
    setAnalysis(null);
    setMc(null);
  }, [sid, selected]);
  async function act(action: string) {
    if (!sid) return;
    setError("");
    try {
      await api(`/studies/${sid}/${action}`, {});
      await refresh();
    } catch (e) {
      setError(String(e));
    }
  }
  async function create(problem: Problem) {
    setBusy(true);
    setError("");
    try {
      await api("/problems/validate", problem);
      await api("/problems", problem);
      const s = await api<Study>("/studies", problem);
      setStudies((old) => [s, ...old]);
      setSid(s.id);
      setEvals([]);
      setFront([]);
      setHistory([]);
      select(null);
      compare(null);
      setBuilder(false);
      setView("overview");
    } catch (e) {
      setError(String(e));
    } finally {
      setBusy(false);
    }
  }
  function chooseStudy(id: string) {
    currentSid.current = id;
    requestSequence.current++;
    setSid(id);
    select(null);
    compare(null);
    setEvals([]);
    setHistory([]);
    setFront([]);
  }
  async function analyze(kind: string, method = "central") {
    if (!sid || !chosen || !p) return;
    const identity = analysisIdentity.current;
    setBusy(true);
    setError("");
    try {
      const parameter = currentEvaluator?.parameters[0];
      const means: Record<string, number> = {
        load: 1000,
        density: 1.225,
        heat: 100,
        voltage: 5,
      };
      const mean = means[parameter ?? ""] ?? 1;
      const body =
        kind === "robustness"
          ? {
              candidate_id: chosen.id,
              samples,
              seed: p.seed,
              parameters: parameter
                ? [
                    {
                      id: parameter,
                      distribution: "uniform",
                      low: mean * (1 - spread / 100),
                      high: mean * (1 + spread / 100),
                    },
                  ]
                : [],
            }
          : { candidate_id: chosen.id, method };
      const result = await api<Record<string, unknown>>(
        `/studies/${sid}/analysis/${kind}`,
        body,
      );
      if (analysisIdentity.current !== identity) return;
      if (kind === "robustness") setMc(result);
      else setAnalysis(result);
    } catch (e) {
      setError(String(e));
    } finally {
      setBusy(false);
    }
  }
  const total = studies.reduce((n, s) => n + s.calls, 0),
    running = studies.filter((s) => s.state === "RUNNING").length;
  return (
    <div className="app-shell">
      <aside className="sidebar">
        <a className="brand" href="#">
          <span className="brand-mark">
            <Atom size={25} />
          </span>
          <span>
            UEOS<span className="brand-sub">ENGINEERING STUDIO</span>
          </span>
          <span className="version">0.1</span>
        </a>
        <div className="workspace-switch">
          <span className="workspace-icon">L</span>
          <div>
            Local workspace<small>Personal engineering lab</small>
          </div>
          <ChevronDown size={14} />
        </div>
        <div className="nav-label">WORKSPACE</div>
        <nav>
          {tabs.map(([id, label, Icon]) => (
            <button
              key={id}
              className={view === id ? "nav-item active" : "nav-item"}
              onClick={() => setView(id)}
            >
              <Icon size={17} />
              {label}
              {id === "overview" && (
                <span className="nav-count">{studies.length}</span>
              )}
            </button>
          ))}
        </nav>
        <div className="nav-label studies-label">
          YOUR STUDIES
          <button aria-label="New study" onClick={() => setBuilder(true)}>
            <Plus size={15} />
          </button>
        </div>
        <label className="search">
          <Search size={14} />
          <input
            aria-label="Search studies"
            placeholder="Find a study…"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </label>
        <div className="study-list">
          {studies
            .filter((s) =>
              s.problem.name.toLowerCase().includes(search.toLowerCase()),
            )
            .map((s) => (
              <button
                key={s.id}
                className={`study-link ${s.id === sid ? "selected" : ""}`}
                onClick={() => chooseStudy(s.id)}
              >
                <span className={`status-dot ${s.state.toLowerCase()}`} />
                <span>
                  {s.problem.name}
                  <small>
                    {s.problem.algorithm.name.toUpperCase()} · {s.calls}{" "}
                    evaluations
                  </small>
                </span>
                <ChevronRight size={13} />
              </button>
            ))}
          {!studies.length && (
            <p className="sidebar-empty">
              Your first study starts here.
              <br />
              Choose a model and define its design space.
            </p>
          )}
        </div>
        <div className="sidebar-bottom">
          <div className="local-status">
            <span className="cyan-dot" /> LOCAL-FIRST ENGINE<span>ONLINE</span>
          </div>
          <p>
            Computed on your machine.
            <br />
            Your engineering data stays local.
          </p>
          <button onClick={() => setView("help")} className="nav-item">
            <CircleHelp size={16} />
            Documentation & methods
          </button>
          <div className="profile">
            <div>EN</div>
            <span>
              Engineering workspace<small>Independent · reproducible</small>
            </span>
            <Settings2 size={16} />
          </div>
        </div>
      </aside>
      <main className="main">
        <header className="topbar">
          <div className="breadcrumbs">
            Workspace
            <ChevronRight size={13} />
            <span>{study?.problem.name ?? "Optimization studio"}</span>
          </div>
          <div className="topbar-right">
            <span className="local-badge">
              <span className="cyan-dot" />
              Local engine
            </span>
            <a
              href="/docs"
              target="_blank"
              rel="noreferrer"
              className="icon-button"
              aria-label="API documentation"
            >
              <Terminal size={17} />
            </a>
          </div>
        </header>
        <div className="page">
          <div className="page-heading">
            <div>
              <div className="eyebrow">
                <span className="cyan-line" />
                UNIVERSAL ENGINEERING OPTIMIZATION
              </div>
              <h1>
                {builder
                  ? "Build a new study"
                  : (study?.problem.name ?? "Explore better engineering.")}
              </h1>
              <p>
                {builder
                  ? "Define your variables, constraints, and optimization strategy."
                  : study
                    ? "A reproducible view of your design decisions and computed trade-offs."
                    : "Define the problem. Discover the trade-offs. Make an informed design decision."}
              </p>
            </div>
            <button className="primary" onClick={() => setBuilder(!builder)}>
              {builder ? <X size={16} /> : <Plus size={16} />}{" "}
              {builder ? "Close builder" : "New study"}
            </button>
          </div>
          {error && (
            <div role="alert" className="error error-banner">
              {error}
              <button aria-label="Dismiss error" onClick={() => setError("")}>
                <X size={15} />
              </button>
            </div>
          )}
          <div className="stats">
            <Stat
              label="TOTAL STUDIES"
              value={studies.length}
              detail={`${studies.filter((s) => s.state === "COMPLETED").length} completed · ${studies.filter((s) => s.state === "FAILED").length} failed`}
              icon={<Layers3 size={18} />}
            />
            <Stat
              label="ACTIVE STUDIES"
              value={running}
              detail={
                running
                  ? "Computing design candidates"
                  : "Engine ready for a new study"
              }
              icon={<Activity size={18} />}
            />
            <Stat
              label="EVALUATOR CALLS"
              value={total}
              detail="Actual recorded model executions"
              icon={<BarChart3 size={18} />}
            />
            <Stat
              label="FEASIBLE DESIGNS"
              value={
                evals.filter((e) => e.feasible && e.status === "OK").length
              }
              detail="In the selected study"
              icon={<ShieldCheck size={18} />}
            />
          </div>
          {builder ? (
            <div className="builder-layout">
              <section className="panel">
                <div className="model-picker">
                  <FlaskConical size={18} />
                  <label>
                    Evaluation model
                    <select
                      aria-label="Evaluation model"
                      value={model}
                      onChange={(e) => setModel(e.target.value)}
                    >
                      {catalog.map((e) => (
                        <option key={e.id} value={e.id}>
                          {e.template.name}
                        </option>
                      ))}
                    </select>
                  </label>
                </div>
                {catalog.find((e) => e.id === model) && (
                  <Builder
                    key={model}
                    problem={{
                      ...catalog.find((e) => e.id === model)!.template,
                      algorithm: {
                        ...catalog.find((e) => e.id === model)!.template
                          .algorithm,
                        name:
                          catalog.find((e) => e.id === model)!.template
                            .objectives.length > 1
                            ? "nsga2"
                            : "de",
                      },
                    }}
                    onSave={create}
                    busy={busy}
                    parameters={catalog.find((e) => e.id === model)?.parameters}
                  />
                )}
              </section>
              <div>
                <section className="panel model-note">
                  <span className="eyebrow">MODEL NOTES</span>
                  <h2>Engineering, with context.</h2>
                  <p>{catalog.find((e) => e.id === model)?.description}</p>
                  <p>
                    Units are declared by the model. Editing unit labels does
                    not convert numbers. Environmental and material constants
                    are illustrative inputs.
                  </p>
                  <div className="notice">
                    <ShieldCheck size={18} />
                    Feasible means the configured residual tests pass. It does
                    not mean a design is physically validated.
                  </div>
                </section>
                {p && (
                  <Suspense
                    fallback={
                      <div className="panel empty">Loading viewport…</div>
                    }
                  >
                    <Viewport
                      model={model}
                      x={Object.fromEntries(
                        catalog
                          .find((e) => e.id === model)
                          ?.template.variables.map((v) => [v.id, v.initial]) ??
                          [],
                      )}
                    />
                  </Suspense>
                )}
              </div>
            </div>
          ) : !study ? (
            <>
              <section className="welcome panel">
                <div className="welcome-content">
                  <span className="eyebrow">YOUR NEXT DESIGN STARTS HERE</span>
                  <h2>
                    One workspace.
                    <br />
                    Many possible solutions.
                  </h2>
                  <p>
                    Turn engineering questions into reproducible optimization
                    studies. Start with a verified analytical model, then
                    explore what matters.
                  </p>
                  <button className="primary" onClick={() => setBuilder(true)}>
                    Create your first study
                    <ArrowRight size={16} />
                  </button>
                  <div className="welcome-tags">
                    <span>
                      <Check size={13} />
                      13 analytical models
                    </span>
                    <span>
                      <Check size={13} />7 optimizers
                    </span>
                    <span>
                      <Check size={13} />
                      No external solver required
                    </span>
                  </div>
                </div>
                <div className="welcome-graphic" aria-hidden="true">
                  <div className="orbit orbit1" />
                  <div className="orbit orbit2" />
                  <div className="orbit orbit3" />
                  <Atom size={90} />
                  <span className="graphic-label">
                    DESIGN SPACE / UNEXPLORED
                  </span>
                </div>
              </section>
              <div className="subheading">
                <h2>Start with an engineering model</h2>
                <span>ILLUSTRATIVE ANALYTICAL EXAMPLES</span>
              </div>
              <div className="model-cards">
                {["beam", "wing", "thermal", "electrical"].map((name, i) => (
                  <button
                    className="model-card panel"
                    key={name}
                    onClick={() => {
                      setModel(name);
                      setBuilder(true);
                    }}
                  >
                    <div className={`model-icon model-${name}`}>
                      {[<Box />, <GitBranch />, <Activity />, <Atom />][i]}
                    </div>
                    <span className="micro">
                      {["STRUCTURAL", "AEROSPACE", "THERMAL", "ELECTRICAL"][i]}
                    </span>
                    <h3>
                      {
                        [
                          "Cantilever beam",
                          "Wing sizing",
                          "Thermal resistance",
                          "RC network",
                        ][i]
                      }
                    </h3>
                    <p>
                      {
                        [
                          "Balance mass and tip deflection.",
                          "Explore drag and structural weight.",
                          "Trade temperature against mass.",
                          "Tune cutoff and resistor power.",
                        ][i]
                      }
                    </p>
                    <span className="model-card-footer">
                      Configure study
                      <ArrowRight size={15} />
                    </span>
                  </button>
                ))}
              </div>
            </>
          ) : (
            <>
              <div className="study-toolbar">
                <div>
                  <span className={`state-badge ${study.state.toLowerCase()}`}>
                    <span className="status-dot" />
                    {study.state}
                  </span>
                  <span className="micro">
                    {study.problem.algorithm.name.toUpperCase()}
                  </span>
                  <span className="muted">
                    Seed {study.problem.seed} · {study.calls}/
                    {study.problem.budget} calls
                  </span>
                </div>
                <div className="controls">
                  {["VALIDATED", "PAUSED"].includes(study.state) && (
                    <button
                      className="primary small"
                      onClick={() =>
                        act(study.state === "PAUSED" ? "resume" : "start")
                      }
                    >
                      <Play size={14} />
                      {study.state === "PAUSED" ? "Resume" : "Start study"}
                    </button>
                  )}
                  {study.state === "RUNNING" && (
                    <button onClick={() => act("pause")}>
                      <Pause size={14} />
                      Pause
                    </button>
                  )}
                  {["VALIDATED", "RUNNING", "PAUSED", "PAUSING"].includes(
                    study.state,
                  ) && (
                    <button onClick={() => act("cancel")}>
                      <Square size={13} />
                      Cancel
                    </button>
                  )}
                  <a className="button" href={exportUrl(study.id)} download>
                    <ArrowDownToLine size={14} />
                    Export JSON
                  </a>
                  <a
                    className="button"
                    href={exportUrl(study.id, "csv")}
                    download
                  >
                    CSV
                  </a>
                </div>
              </div>
              <div className="progress-track">
                <div
                  style={{
                    width: `${(100 * study.calls) / study.problem.budget}%`,
                  }}
                />
              </div>
              <div className="workspace-tabs">
                {tabs.map(([id, label]) => (
                  <button
                    className={view === id ? "active" : ""}
                    onClick={() => setView(id)}
                    key={id}
                  >
                    {label}
                  </button>
                ))}
              </div>
              <div className="workspace-grid">
                <div className="workspace-center">
                  {evals.length > 1 && (
                    <div className="panel playback">
                      <button
                        aria-label={
                          playing ? "Pause playback" : "Play recorded history"
                        }
                        onClick={() => {
                          if (playing) setPlaying(false);
                          else {
                            setPlayhead(1);
                            setPlaying(true);
                          }
                        }}
                      >
                        {playing ? <Pause size={14} /> : <Play size={14} />}
                      </button>
                      <label>
                        Recorded history · {playhead || evals.length}/
                        {evals.length}
                        <input
                          aria-label="Recorded evaluation prefix"
                          type="range"
                          min="1"
                          max={evals.length}
                          value={playhead || evals.length}
                          onChange={(e) => {
                            setPlaying(false);
                            setPlayhead(Number(e.target.value));
                          }}
                        />
                      </label>
                      <button
                        onClick={() => {
                          setPlaying(false);
                          setPlayhead(0);
                        }}
                      >
                        Live results
                      </button>
                    </div>
                  )}
                  {(view === "overview" || view === "pareto") && p && (
                    <ParetoChart
                      evaluations={visible}
                      front={visibleFront}
                      p={p}
                      onSelect={select}
                    />
                  )}
                  {(view === "overview" || view === "convergence") && (
                    <ConvergenceChart
                      rows={playhead ? history.slice(0, playhead) : history}
                    />
                  )}
                  {(view === "overview" || view === "design") && p && (
                    <Suspense
                      fallback={
                        <div className="panel empty">Loading viewport…</div>
                      }
                    >
                      <Viewport
                        model={p.evaluator}
                        x={
                          chosen?.candidate ??
                          Object.fromEntries(
                            p.variables.map((v) => [v.id, v.initial]),
                          )
                        }
                        comparison={against?.candidate}
                      />
                    </Suspense>
                  )}
                  {view === "pareto" && p && sid && (
                    <Hypervolume sid={sid} p={p} />
                  )}
                  {view === "design" && p && (
                    <VariableDistributions p={p} es={evals} />
                  )}
                  {view === "design" && p && (
                    <DesignSpace evaluations={evals} p={p} />
                  )}
                  {view === "design" && p && <ScatterMatrix p={p} es={evals} />}
                  {view === "sensitivity" && (
                    <section className="panel analysis-panel">
                      <div className="panel-title">
                        <h3>Parameter sensitivity</h3>
                        <Activity size={17} />
                      </div>
                      <p className="muted">
                        Analyze candidate #{chosen?.id ?? "—"}. Derivatives use
                        original objective units per variable unit.
                      </p>
                      <div className="controls">
                        <button
                          disabled={!chosen || busy}
                          onClick={() => analyze("sensitivity")}
                        >
                          Central differences
                        </button>
                        <button
                          disabled={!chosen || busy}
                          onClick={() => analyze("sensitivity", "forward")}
                        >
                          Forward differences
                        </button>
                        <button
                          disabled={!chosen || busy}
                          onClick={() => analyze("sensitivity", "morris")}
                        >
                          Morris global effects
                        </button>
                      </div>
                      {analysis?.derivatives ? (
                        <SensitivityChart
                          data={
                            analysis.derivatives as Record<
                              string,
                              Record<string, number | null>
                            >
                          }
                        />
                      ) : analysis ? (
                        <pre>{JSON.stringify(analysis, null, 2)}</pre>
                      ) : (
                        <div className="empty">
                          Select a candidate and run an analysis.
                        </div>
                      )}
                      {!!analysis?.responses && (
                        <ResponsePlots
                          data={
                            analysis.responses as Record<
                              string,
                              {
                                variable_value: number;
                                objectives: Record<string, number>;
                              }[]
                            >
                          }
                          p={p!}
                        />
                      )}
                      {!!analysis?.rankings && (
                        <pre>{JSON.stringify(analysis.rankings, null, 2)}</pre>
                      )}
                      <p className="fine">
                        Analysis calls are separate from the completed
                        optimization budget. Finite differences are local
                        estimates; step size affects truncation and roundoff.
                      </p>
                    </section>
                  )}
                  {view === "robustness" && (
                    <section className="panel analysis-panel">
                      <div className="panel-title">
                        <h3>Uncertainty & robustness</h3>
                        <ShieldCheck size={17} />
                      </div>
                      <p className="muted">
                        Seeded Monte Carlo estimates for candidate #
                        {chosen?.id ?? "—"}. Common random numbers enable
                        repeatable comparisons.
                      </p>
                      {currentEvaluator?.parameters.length ? (
                        <>
                          <div className="form-grid">
                            <label>
                              Monte Carlo samples
                              <input
                                type="number"
                                min="2"
                                max="10000"
                                value={samples}
                                onChange={(e) =>
                                  setSamples(Number(e.target.value))
                                }
                              />
                            </label>
                            <label>
                              {currentEvaluator.parameters[0]} uniform range ± %
                              <input
                                type="number"
                                min="0.1"
                                max="99"
                                value={spread}
                                onChange={(e) =>
                                  setSpread(Number(e.target.value))
                                }
                              />
                            </label>
                          </div>
                          <button
                            className="primary"
                            disabled={!chosen || busy}
                            onClick={() => analyze("robustness")}
                          >
                            Propagate uncertainty
                            <ArrowRight size={15} />
                          </button>
                          {mc && (
                            <>
                              <div className="notice">
                                Estimated failure probability:{" "}
                                {fmt(mc.failure_probability as number)} · 95%
                                Wilson interval:{" "}
                                {(mc.failure_interval as number[])
                                  .map((n) => fmt(n))
                                  .join(" – ")}
                              </div>
                              <RobustnessCharts
                                data={mc}
                                nominal={chosen?.objectives ?? {}}
                              />
                            </>
                          )}
                        </>
                      ) : (
                        <div className="empty">
                          This benchmark has no registered uncertain
                          environmental parameters. Choose an engineering model.
                        </div>
                      )}
                      <p className="fine">
                        Observed sample feasibility is not a guaranteed
                        probability bound. Worst observed samples are not global
                        worst cases.
                      </p>
                    </section>
                  )}
                  {view === "help" && <Help />}
                  {sid && <Timeline sid={sid} state={study.state} />}
                  <section className="panel evaluation-panel">
                    <div className="panel-title">
                      <h3>
                        Evaluation history
                        <span className="count-tag">{evals.length}</span>
                      </h3>
                      <span className="micro">
                        {study.reason ?? "AWAITING EXECUTION"}
                      </span>
                    </div>
                    <div className="table-scroll">
                      <table>
                        <thead>
                          <tr>
                            <th>DESIGN</th>
                            <th>STATUS</th>
                            {p?.objectives.map((o) => (
                              <th key={o.id}>
                                {o.id} <small>{o.unit}</small>
                              </th>
                            ))}
                            <th>VIOLATION</th>
                            <th>TIME</th>
                          </tr>
                        </thead>
                        <tbody>
                          {evals
                            .slice(-100)
                            .reverse()
                            .map((e) => (
                              <tr
                                tabIndex={0}
                                aria-selected={chosen?.id === e.id}
                                key={e.id}
                                onClick={() => select(e.id)}
                                onKeyDown={(k) => {
                                  if (k.key === "Enter") select(e.id);
                                }}
                              >
                                <td className="mono">
                                  D-{String(e.id).padStart(4, "0")}
                                </td>
                                <td>
                                  <span
                                    className={`feasibility ${e.status !== "OK" ? "failed" : e.feasible ? "feasible" : "infeasible"}`}
                                  >
                                    {e.status !== "OK"
                                      ? e.status
                                      : e.feasible
                                        ? "Feasible"
                                        : "Infeasible"}
                                  </span>
                                </td>
                                {p?.objectives.map((o) => (
                                  <td className="mono" key={o.id}>
                                    {fmt(e.objectives[o.id])}
                                  </td>
                                ))}
                                <td className="mono">
                                  {e.status === "OK" ? fmt(e.violation) : "—"}
                                </td>
                                <td className="mono">
                                  {fmt(e.duration * 1000)} ms
                                </td>
                              </tr>
                            ))}
                        </tbody>
                      </table>
                      {!evals.length && (
                        <div className="empty">
                          No evaluations recorded. Start this study to compute
                          candidates.
                        </div>
                      )}
                    </div>
                    <div className="table-caption">
                      Showing latest {Math.min(evals.length, 100)} evaluations ·
                      click a row to inspect
                    </div>
                  </section>
                </div>
                <aside className="inspector panel">
                  <div className="panel-title">
                    <h3>Design inspector</h3>
                    <Target size={16} />
                  </div>
                  {chosen && p ? (
                    <>
                      <div className="candidate-heading">
                        <span className="micro">SELECTED CANDIDATE</span>
                        <h2>D-{String(chosen.id).padStart(4, "0")}</h2>
                        <span
                          className={`feasibility ${chosen.feasible ? "feasible" : "infeasible"}`}
                        >
                          {chosen.status === "OK"
                            ? chosen.feasible
                              ? "All configured constraints satisfied"
                              : "Constraint violation"
                            : chosen.status}
                        </span>
                      </div>
                      <div className="inspector-section">
                        <span className="eyebrow">OBJECTIVE VALUES</span>
                        {p.objectives.map((o) => (
                          <div className="inspector-value" key={o.id}>
                            <span>
                              {o.id}
                              <small>
                                {o.direction === "min"
                                  ? "↓ Minimize"
                                  : "↑ Maximize"}
                              </small>
                            </span>
                            <strong>
                              {fmt(chosen.objectives[o.id])}
                              <small>{o.unit}</small>
                            </strong>
                          </div>
                        ))}
                      </div>
                      <div className="inspector-section">
                        <span className="eyebrow">DESIGN VARIABLES</span>
                        {p.variables.map((v) => (
                          <div className="detail-row" key={v.id}>
                            <span>{v.id}</span>
                            <span className="mono">
                              {typeof chosen.candidate[v.id] === "number"
                                ? fmt(chosen.candidate[v.id] as number)
                                : String(chosen.candidate[v.id])}{" "}
                              <small>{v.unit}</small>
                            </span>
                          </div>
                        ))}
                      </div>
                      <div className="inspector-section">
                        <span className="eyebrow">CONSTRAINT RESIDUALS</span>
                        {p.constraints.length ? (
                          p.constraints.map((c) => (
                            <div className="detail-row" key={c.id}>
                              <span>{c.id}</span>
                              <span className="mono">
                                {fmt(chosen.residuals[c.id])}{" "}
                                <small>{c.unit}</small>
                              </span>
                            </div>
                          ))
                        ) : (
                          <p className="muted">Bounds only</p>
                        )}
                      </div>
                      <div className="inspector-section">
                        <button
                          className="wide"
                          onClick={() =>
                            compare(comparison === chosen.id ? null : chosen.id)
                          }
                        >
                          <GitBranch size={14} />
                          {comparison === chosen.id
                            ? "Clear comparison"
                            : "Pin for comparison"}
                        </button>
                        {against && (
                          <div className="comparison">
                            <span className="micro">
                              COMPARED TO D-{against.id}
                            </span>
                            {p.objectives.map((o) => (
                              <div className="detail-row" key={o.id}>
                                <span>Δ {o.id}</span>
                                <strong>
                                  {fmt(
                                    chosen.objectives[o.id] -
                                      against.objectives[o.id],
                                  )}
                                </strong>
                              </div>
                            ))}
                            <p className="fine">
                              Deltas are selected minus pinned. Trade-offs
                              require engineering judgment.
                            </p>
                          </div>
                        )}
                      </div>
                      <div className="inspector-section provenance">
                        <ShieldCheck size={14} />
                        <span>
                          Evaluator v{chosen.evaluator_version}
                          <br />
                          Seed {p.seed} · {chosen.calls} model call(s)
                        </span>
                      </div>
                      {chosen.error && <p className="error">{chosen.error}</p>}
                      <p className="fine inspector-footnote">
                        Results reflect this mathematical model and configured
                        tolerances. No global optimality claim.
                      </p>
                    </>
                  ) : (
                    <div className="empty">
                      <Target size={26} />
                      Select a computed candidate to inspect its objectives,
                      constraints, and provenance.
                    </div>
                  )}
                </aside>
              </div>
            </>
          )}
          {view === "help" && !study && <Help />}
          <footer className="page-footer">
            <span>
              <Atom size={13} /> UEOS v0.1.0
            </span>
            <span>Transparent models. Reproducible decisions.</span>
            <span>LOCAL / SI UNITS / OPEN SOURCE</span>
          </footer>
        </div>
      </main>
    </div>
  );
}
function Stat({
  label,
  value,
  detail,
  icon,
}: {
  label: string;
  value: number;
  detail: string;
  icon: React.ReactNode;
}) {
  return (
    <div className="stat">
      <div className="stat-top">
        <span>{label}</span>
        {icon}
      </div>
      <strong>{value.toLocaleString()}</strong>
      <span className="stat-detail">{detail}</span>
    </div>
  );
}
function Help() {
  return (
    <section className="panel analysis-panel">
      <h2>Scientific methods & limits</h2>
      <p>
        Inequalities are feasible when residual ≤ tolerance. Equalities use
        absolute residual ≤ tolerance. Violations are divided by configured
        scales. Objective signs change for ranking; displayed and exported
        values retain original units.
      </p>
      <p>
        NSGA-II uses nondominated sorting, constraint dominance, crowding and
        elitist survivor selection. Convergence and feasibility are algorithmic
        observations, not proof of physical validity or global optimality.
      </p>
      <p>
        Beam: Euler–Bernoulli cantilever, small deflection. Wing: steady lift
        and parabolic drag polar, illustrative weight proxy. Thermal: steady
        conduction and convection. RC: ideal unloaded first-order network.
      </p>
      <p>
        Evolutionary resume preserves RNG and population at evaluation
        boundaries. SciPy local resume restarts from the best recorded
        candidate. Pause, cancel and timeouts are cooperative.
      </p>
      <a className="button" href="/docs">
        Open API reference
        <ArrowRight size={14} />
      </a>
    </section>
  );
}
