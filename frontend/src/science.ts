import type { Evaluation } from "./types";
export function prefixFront(es: Evaluation[]): Evaluation[] {
  const valid = es.filter((e) => e.feasible && e.status === "OK");
  if (!valid.length) return [];
  if (valid[0].normalized.length <= 2) {
    const sorted = [...valid].sort(
      (a, b) =>
        a.normalized[0] - b.normalized[0] ||
        (a.normalized[1] ?? 0) - (b.normalized[1] ?? 0),
    );
    let best = Infinity;
    let last: string | null = null;
    return sorted.filter((e) => {
      const y = e.normalized.length === 1 ? e.normalized[0] : e.normalized[1],
        key = JSON.stringify(e.normalized);
      if (y < best || key === last) {
        best = y;
        last = key;
        return true;
      }
      return false;
    });
  }
  return valid.filter(
    (a) =>
      !valid.some(
        (b) =>
          b.normalized.every((v, i) => v <= a.normalized[i]) &&
          b.normalized.some((v, i) => v < a.normalized[i]),
      ),
  );
}
