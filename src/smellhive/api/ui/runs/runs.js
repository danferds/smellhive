import { attemptCard } from "../agents/timeline.js";
import { api } from "../core/api.js";
import { $, el, fill, icon } from "../core/dom.js";
import { duration, tokens } from "../core/format.js";
import { REASONS, STATUS_ICONS } from "../core/labels.js";
import { view } from "../core/store.js";
import { renderTabs, showView } from "../editor/tabs.js";
import { log } from "../panel/output.js";

const POLL_MS = 10_000;
const RUN_ICONS = {
  running: "codicon-loading codicon-modifier-spin",
  complete: "codicon-pass",
  incomplete: "codicon-warning",
};
const RUN_LABELS = { running: "em andamento", complete: "completa", incomplete: "incompleta" };
const OUTCOME_TEXT = {
  resolved: "resolvida",
  unresolved: "não resolvida",
  skipped: "ignorada",
  running: "em andamento",
  queued: "aguardando",
};
const COUNTED = ["resolved", "unresolved", "skipped"];
const runs = { list: [], detail: null, expanded: new Set(), closed: new Set() };

export async function refreshRuns() {
  try {
    runs.list = await api("/runs");
  } catch (error) {
    log(`Não foi possível listar as execuções: ${error.message}`, "error");
  }
  if (!$("runs-view").hidden) renderRunList();
  if (view.runId) await refreshRun();
}

export function startRunsPolling() {
  setInterval(() => {
    const watching = !$("runs-view").hidden || view.name === "run";
    if (!document.hidden && watching) refreshRuns();
  }, POLL_MS);
}

export function renderRunList() {
  if (!runs.list.length) {
    fill("runs", el("p", { class: "agents-summary" }, "Nenhuma execução em runs/ ainda."));
    return;
  }
  const running = runs.list.filter((r) => r.status === "running").length;
  const groups = new Map();
  for (const run of runs.list) {
    const key = run.group || "execuções avulsas";
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key).push(run);
  }
  fill(
    "runs",
    el(
      "p",
      { class: "agents-summary" },
      `${runs.list.length} execução(ões)${running ? ` · ${running} em andamento` : ""}`,
    ),
    [...groups].map(([key, items]) => group(key, items)),
  );
}

function group(key, items) {
  const details = el(
    "details",
    { class: "agents-section", open: !runs.closed.has(key) },
    el("summary", { class: "section-header" }, icon("codicon-chevron-right", "chevron"), `${key.toUpperCase()} (${items.length})`),
    items.map(runRow),
  );
  details.querySelector("summary").addEventListener("click", () => {
    if (details.open) runs.closed.add(key);
    else runs.closed.delete(key);
  });
  return details;
}

function runRow(run) {
  const active = view.name === "run" && view.runId === run.id ? " active" : "";
  const progress =
    run.status === "running"
      ? el("span", { class: "live" }, `${run.done}/${run.total ?? "?"} ocorrências terminadas`)
      : el("span", { class: "agent-line" }, counters(run.outcomes), run.duration_s ? ` ${duration(run.duration_s)}` : "");
  const prefix = `${run.project}.`;
  const module = run.module.startsWith(prefix) ? run.module.slice(prefix.length) : run.module;
  return el(
    "div",
    {
      class: `queue-row run-row${active}`,
      title: `${run.id}\n${run.model}${run.error ? `\n${run.error}` : ""}`,
      onclick: () => openRun(run.id),
    },
    icon(RUN_ICONS[run.status], `run-${run.status}`),
    el("span", { class: "queue-text" }, el("span", { class: "label" }, `${module} · run-${run.run}`), progress),
  );
}

function counters(outcomes) {
  return el(
    "span",
    { class: "counters" },
    COUNTED.filter((s) => outcomes[s]).map((s) =>
      el("span", { class: `counter status-${s}`, title: OUTCOME_TEXT[s] }, icon(STATUS_ICONS[s]), String(outcomes[s])),
    ),
  );
}

export async function openRun(id) {
  if (view.runId !== id) runs.expanded.clear();
  view.runId = id;
  view.runTitle = id.split("/").slice(-2).join(" · ");
  showView("run");
  await refreshRun();
  if (!$("runs-view").hidden) renderRunList();
}

async function refreshRun() {
  const id = view.runId;
  try {
    const detail = await api(`/runs/detail?id=${encodeURIComponent(id)}`);
    if (view.runId === id) runs.detail = detail;
  } catch (error) {
    log(`Não foi possível carregar a execução: ${error.message}`, "error");
    return;
  }
  if (view.runId === id) renderRun();
}

function renderRun() {
  const d = runs.detail;
  const { info, summary } = d;
  const outcomes = new Map(d.outcomes.map((o) => [o.occurrence_id, o]));
  const ids = summary.occurrence_ids ?? [...new Set([...d.occurrences.map((o) => o.occurrence_id), ...outcomes.keys()])];
  const facts = [
    info.model,
    RUN_LABELS[info.status],
    info.duration_s ? duration(info.duration_s) : null,
    summary.tokens ? `${tokens(summary.tokens)} tokens` : null,
  ].filter(Boolean);
  fill(
    "run",
    el(
      "header",
      { class: "timeline-header" },
      el("h2", {}, `${info.project} · ${info.target_file} · run-${info.run}`),
      el("p", {}, facts.join(" · ")),
    ),
    info.error ? el("pre", { class: "error" }, info.error) : null,
    el("section", { class: "run-occurrences" }, ids.map((id) => occurrenceBlock(id, outcomes.get(id), d))),
  );
  renderTabs();
}

function occurrenceBlock(id, outcome, d) {
  const attempts = d.attempts.filter((a) => a.occurrence_id === id);
  const status = outcome?.status ?? (d.info.status === "running" && attempts.length ? "running" : "queued");
  const open = runs.expanded.has(id);
  const details = d.occurrences.find((o) => o.occurrence_id === id)?.details;
  const parts = [OUTCOME_TEXT[status]];
  if (outcome?.attempts !== undefined) parts.push(`${outcome.attempts} tentativa(s)`);
  else if (attempts.length) parts.push(`${attempts.length} tentativa(s) até agora`);
  if (outcome?.reason) parts.push(REASONS[outcome.reason] ?? outcome.reason);
  return el(
    "div",
    { class: "run-occurrence" },
    el(
      "div",
      { class: "queue-row", onclick: () => toggle(id) },
      icon(open ? "codicon-chevron-down" : "codicon-chevron-right", "chevron"),
      icon(STATUS_ICONS[status], `status-${status}`),
      el(
        "span",
        { class: "queue-text" },
        el("span", { class: "label" }, id),
        el("span", { class: "agent-line" }, parts.join(" · ")),
        details ? el("span", { class: "agent-line" }, details) : null,
      ),
    ),
    open ? el("div", { class: "run-attempts" }, attempts.length ? attempts.map(attemptCard) : noAttempts(outcome)) : null,
  );
}

function noAttempts(outcome) {
  const text =
    outcome?.status === "skipped"
      ? `Removida pela refatoração de ${outcome.removed_by}.`
      : "Nenhuma tentativa terminou ainda.";
  return el("p", { class: "empty" }, text);
}

function toggle(id) {
  if (runs.expanded.has(id)) runs.expanded.delete(id);
  else runs.expanded.add(id);
  renderRun();
}
