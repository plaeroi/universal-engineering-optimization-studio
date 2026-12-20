import { render, screen, fireEvent } from "@testing-library/react";
import { describe, it, expect, vi } from "vitest";
import { Builder, validateProblem } from "./Builder";
import type { Problem } from "./types";
const problem: Problem = {
  schema_version: "1.0",
  metadata: {},
  robust: null,
  id: "test",
  name: "Sphere",
  variables: [
    {
      id: "x",
      name: "x",
      description: "",
      scale: null,
      kind: "continuous",
      lower: -5,
      upper: 5,
      initial: 0,
      unit: "1",
      categories: [],
    },
  ],
  objectives: [
    {
      id: "f",
      direction: "min",
      unit: "1",
      description: "",
      source: "evaluator",
    },
  ],
  constraints: [],
  algorithm: {
    name: "random",
    population: 24,
    mutation: 0.15,
    differential_weight: 0.8,
    crossover: 0.9,
    elitism: 1,
    penalty: 100,
    constraint_method: "dominance",
  },
  budget: 200,
  seed: 42,
  termination: {
    seconds: 60,
    generations: 1000,
    tolerance: 1e-8,
    stagnation: null,
    evaluation_timeout: 10,
  },
  evaluator: "sphere",
};
describe("Problem builder", () => {
  it.each([-1, 0, 1.5, 100001])("rejects invalid budget %s", (budget) => {
    expect(validateProblem({ ...problem, budget })).toMatch(/budget/);
  });
  it("rejects zero constraint scales", () => {
    expect(
      validateProblem({
        ...problem,
        constraints: [
          {
            id: "g",
            kind: "inequality",
            tolerance: 0,
            scale: 0,
            unit: "1",
            description: "",
          },
        ],
      }),
    ).toMatch(/scales/);
  });
  it("uses derivative-free robust configuration and explicit sample budget", () => {
    const submit = vi.fn();
    render(
      <Builder
        problem={problem}
        onSave={submit}
        busy={false}
        parameters={["load"]}
      />,
    );
    fireEvent.click(screen.getByText("Uncertainty & robust optimization"));
    fireEvent.click(screen.getByLabelText("Optimize under uncertainty"));
    fireEvent.change(screen.getByLabelText("Samples per candidate"), {
      target: { value: "8" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Create study" }));
    expect(submit).toHaveBeenCalledWith(
      expect.objectContaining({
        robust: expect.objectContaining({ samples: 8 }),
        algorithm: expect.objectContaining({ name: "ga" }),
      }),
    );
  });
  it("blocks invalid bounds before submission", () => {
    const submit = vi.fn();
    render(<Builder problem={problem} onSave={submit} busy={false} />);
    fireEvent.change(screen.getByLabelText("x lower bound"), {
      target: { value: "6" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Create study" }));
    expect(submit).not.toHaveBeenCalled();
    expect(screen.getByRole("alert")).toHaveTextContent("bounds");
  });
  it("submits algorithm seed and budget edits", () => {
    const submit = vi.fn();
    render(<Builder problem={problem} onSave={submit} busy={false} />);
    fireEvent.change(screen.getByLabelText("Evaluation budget"), {
      target: { value: "99" },
    });
    fireEvent.change(screen.getByLabelText("Random seed"), {
      target: { value: "7" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Create study" }));
    expect(submit).toHaveBeenCalledWith(
      expect.objectContaining({ budget: 99, seed: 7 }),
    );
  });
});
