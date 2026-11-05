import { renderAgents } from "../agents/agents.js";
import { $, el, fill, icon } from "../core/dom.js";
import { STATUS, STATUS_ICONS } from "../core/labels.js";
import { jobRunning, state } from "../core/store.js";
import { reveal, updateMarkers } from "../editor/source.js";
import { notice } from "./panel.js";

function checkbox(checked, onchange) {
  const input = el("input", {
    type: "checkbox",
    disabled: jobRunning(),
    onclick: (event) => event.stopPropagation(),
    onchange: (event) => onchange(event.target.checked),
  });
  input.checked = checked === true;
  input.indeterminate = checked === "mixed";
  return input;
}

function selection(ids) {
  const count = ids.filter((id) => state.selected.has(id)).length;
  return count === 0 ? false : count === ids.length ? true : "mixed";
}

function toggle(ids, on) {
  for (const id of ids) {
    if (on) state.selected.add(id);
    else state.selected.delete(id);
  }
  renderProblems();
  updateMarkers();
  renderAgents();
}

export function renderProblems() {
  const occurrences = state.analysis?.occurrences ?? [];
  const uncommitted = state.analysis?.uncommitted;
  const warning = uncommitted ? notice(uncommitted, true) : null;
  $("problems-count").textContent = occurrences.length;
  updateRefactorButton();
  if (!occurrences.length) {
    const text = state.analysis
      ? "O DPy não encontrou smells neste arquivo."
      : "Abra um arquivo para ver as ocorrências.";
    fill("problems", warning, el("p", { class: "empty" }, text));
    return;
  }
  const allIds = occurrences.map((o) => o.occurrence_id);
  const groups = {};
  for (const o of occurrences) (groups[o.smell_type] ??= []).push(o);
  fill(
    "problems",
    warning,
    el(
      "div",
      { class: "problems-header" },
      checkbox(selection(allIds), (on) => toggle(allIds, on)),
      el("span", {}, `${state.selected.size} de ${occurrences.length} selecionadas`),
    ),
    ...Object.entries(groups).map(([type, items]) => {
      const ids = items.map((o) => o.occurrence_id);
      return el(
        "div",
        { class: "group" },
        el(
          "div",
          { class: "group-title" },
          checkbox(selection(ids), (on) => toggle(ids, on)),
          el("span", {}, type),
          el("span", { class: "badge" }, String(items.length)),
        ),
        ...items.map(problem),
      );
    }),
  );
}

function problem(o) {
  const selected = state.selected.has(o.occurrence_id);
  const status = state.statuses[o.occurrence_id];
  return el(
    "div",
    { class: `problem${selected ? " selected" : ""}`, title: o.occurrence_id, onclick: () => reveal(o) },
    checkbox(selected, (on) => toggle([o.occurrence_id], on)),
    icon("codicon-warning"),
    el("span", { class: "message" }, o.details),
    el("span", { class: "where" }, `${o.function_name} · linha ${o.line_start ?? "?"}`),
    status
      ? el("i", {
          class: `codicon ${STATUS_ICONS[status]} status status-${status}`,
          title: STATUS[status] ?? (status === "running" ? "em andamento" : "na fila"),
        })
      : null,
  );
}

function updateRefactorButton() {
  const problem = state.analysis?.uncommitted ?? state.analysis?.tests.problem;
  $("refactor").disabled = jobRunning() || state.selected.size === 0 || Boolean(problem);
  $("refactor").title = problem ?? "";
  $("refactor-label").textContent = jobRunning()
    ? "Refatorando..."
    : `Refatorar (${state.selected.size})`;
}
