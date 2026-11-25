import { REASONS } from "./labels.js";

export function progressText(job) {
  if (job.status === "queued") return "Na fila";
  const p = job.progress;
  const done = p.outcomes.length;
  const current = p.current ? ` · ${p.current} · tentativa ${p.attempt || 1}` : "";
  return `Refatorando ${done}/${p.total || "?"}${current}`;
}

export function outcomeLine(o) {
  if (o.status === "resolved") {
    return `✓ ${o.occurrence_id}: resolvida em ${o.attempts} tentativa(s), ${duration(o.duration_s)}`;
  }
  if (o.status === "skipped") return `○ ${o.occurrence_id}: ignorada, removida por ${o.removed_by}`;
  return `✗ ${o.occurrence_id}: não resolvida (${REASONS[o.reason] ?? o.reason})`;
}

export function summaryText(summary) {
  const counts = summary.outcomes;
  return (
    `${counts.resolved ?? 0} resolvida(s), ${counts.unresolved ?? 0} não resolvida(s), ` +
    `${counts.skipped ?? 0} ignorada(s) · ${tokens(summary.tokens)} tokens · ${duration(summary.duration_s)}`
  );
}

export function tokens(usage) {
  return `${((usage.input + usage.output) / 1000).toFixed(1)}k`;
}

export function duration(seconds) {
  if (seconds === null || seconds === undefined) return "—";
  if (seconds < 60) return `${Math.round(seconds)} s`;
  const rest = String(Math.round(seconds % 60)).padStart(2, "0");
  return `${Math.floor(seconds / 60)}min${rest}s`;
}
