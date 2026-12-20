import { expect, it } from "vitest";
import { prefixFront } from "./science";
import type { Evaluation } from "./types";
it("recomputes genuine prefix Pareto sets and preserves duplicate designs", () => {
  const es = [
    [1, 3],
    [2, 2],
    [3, 1],
    [4, 4],
    [1, 3],
  ].map(
    (normalized, id) =>
      ({ id, normalized, feasible: true, status: "OK" }) as Evaluation,
  );
  expect(prefixFront(es.slice(0, 1)).map((e) => e.id)).toEqual([0]);
  expect(prefixFront(es).map((e) => e.id)).toEqual([0, 4, 1, 2]);
});
