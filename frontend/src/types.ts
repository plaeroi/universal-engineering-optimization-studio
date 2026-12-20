export type Variable = {
  id: string;
  name: string;
  kind: "continuous" | "integer" | "categorical" | "boolean";
  lower: number | null;
  upper: number | null;
  initial: number | string | boolean;
  categories: string[];
  unit: string;
  description: string;
  scale: number | null;
};
export type Objective = {
  id: string;
  direction: "min" | "max";
  unit: string;
  description: string;
  source: string;
};
export type Constraint = {
  id: string;
  kind: "inequality" | "equality";
  tolerance: number;
  scale: number;
  unit: string;
  description: string;
};
export type Uncertainty = {
  id: string;
  distribution: "uniform" | "normal" | "truncated_normal";
  low?: number;
  high?: number;
  mean?: number;
  std?: number;
};
export type Robust = {
  parameters: Uncertainty[];
  samples: number;
  seed: number;
  formulation: "mean" | "mean_std" | "observed_worst";
  risk: number;
  probability: number;
};
export type Problem = {
  schema_version: "1.0";
  id: string;
  name: string;
  variables: Variable[];
  objectives: Objective[];
  constraints: Constraint[];
  evaluator: string;
  algorithm: {
    name: string;
    population: number;
    mutation: number;
    differential_weight: number;
    crossover: number;
    elitism: number;
    penalty: number;
    constraint_method: "dominance" | "penalty";
  };
  seed: number;
  budget: number;
  termination: {
    generations: number;
    seconds: number;
    tolerance: number;
    stagnation: number | null;
    evaluation_timeout: number;
  };
  metadata: Record<string, unknown>;
  robust: Robust | null;
};
export type Evaluator = {
  id: string;
  version: string;
  description: string;
  parameters: string[];
  template: Problem;
};
export type Study = {
  id: string;
  problem: Problem;
  state: string;
  reason: string | null;
  calls: number;
  created: number;
  updated: number;
};
export type Evaluation = {
  id: number;
  candidate: Record<string, number | string | boolean>;
  objectives: Record<string, number>;
  residuals: Record<string, number>;
  normalized: number[];
  violations: Record<string, number>;
  violation: number;
  feasible: boolean;
  status: string;
  duration: number;
  error: string | null;
  diagnostics: Record<string, unknown>;
  calls: number;
  evaluator_version: string;
};
export type Convergence = {
  evaluation: number;
  calls: number;
  best: number | null;
  violation: number | null;
  feasible_fraction: number;
};
