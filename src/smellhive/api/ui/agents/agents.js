import { openTimeline } from "./timeline.js";
import { api } from "../core/api.js";
import { $, el, fill, icon } from "../core/dom.js";
import { STATUS_ICONS } from "../core/labels.js";
import { agentOf, occurrenceOf, state, view } from "../core/store.js";
import { log } from "../panel/output.js";

export async function loadAgents() {
  try {
    state.agents = await api("/agents");
  } catch (error) {
    log(`Não foi possível listar os agentes: ${error.message}`, "error");
  }
  renderAgents();
}

export function showSidebar(name) {
  for (const button of document.querySelectorAll(".activitybar [data-view]")) {
    button.classList.toggle("active", button.dataset.view === name);
  }
  for (const sidebarView of document.querySelectorAll(".sidebar > .view")) {
    sidebarView.hidden = sidebarView.id !== `${name}-view`;
  }
  if (name === "agents") renderAgents();
}

const COUNTERS = [
  ["resolved", "resolvidas"],
  ["running", "em andamento"],
  ["unresolved", "não resolvidas"],
  ["skipped", "ignoradas"],
  ["queued", "aguardando"],
];
const sectionsOpen = { queue: true, active: true, idle: false };

export function renderAgents() {
  const analysis = state.analysis;
  if (!analysis) {
    fill(
      "agents",
      el("p", { class: "agents-summary" }, "Abra um arquivo para ver os agentes trabalhando."),
      section("idle", `TODOS OS AGENTES (${state.agents.length})`, state.agents.map(idleAgent), true),
    );
    return;
  }
  const byType = (type) => analysis.occurrences.filter((o) => o.smell_type === type);
  const working = state.agents.filter((a) => byType(a.smell_type).length);
  const idle = state.agents.filter((a) => !byType(a.smell_type).length);
  const queue = queueIds();
  fill(
    "agents",
    queueSummary(queue),
    section("queue", state.job ? "FILA DO SUPERVISOR" : "FILA PREVISTA DO SUPERVISOR", queueRows(queue)),
    section(
      "active",
      `AGENTES COM OCORRÊNCIAS (${working.length})`,
      working.map((a) => agentGroup(a, byType(a.smell_type))),
    ),
    section("idle", `SEM OCORRÊNCIAS NESTE ARQUIVO (${idle.length})`, idle.map(idleAgent)),
  );
}

function queueIds() {
  const chosen = state.job ? (id) => id in state.statuses : (id) => state.selected.has(id);
  return state.analysis.order.filter(chosen);
}

function statusOf(id) {
  return state.statuses[id] ?? (state.selected.has(id) ? "queued" : null);
}

function queueSummary(queue) {
  const counts = {};
  for (const id of queue) counts[statusOf(id)] = (counts[statusOf(id)] ?? 0) + 1;
  const what = state.job ? "nesta execução" : "marcadas para refatorar";
  return el(
    "div",
    { class: "agents-summary" },
    el("span", {}, `${queue.length} ocorrência(s) ${what}`),
    el(
      "span",
      { class: "counters" },
      COUNTERS.filter(([status]) => counts[status]).map(([status, label]) =>
        el("span", { class: `counter status-${status}`, title: label }, icon(STATUS_ICONS[status]), String(counts[status])),
      ),
    ),
  );
}

function remembersToggle(details, key) {
  details.querySelector("summary").addEventListener("click", () => {
    sectionsOpen[key] = !details.open;
  });
  return details;
}

function section(key, title, children, forceOpen = false) {
  const details = el(
    "details",
    { class: "agents-section", open: forceOpen || sectionsOpen[key] },
    el("summary", { class: "section-header" }, icon("codicon-chevron-right", "chevron"), title),
    children.length ? children : el("p", { class: "empty section-empty" }, emptyText(key)),
  );
  return remembersToggle(details, key);
}

function emptyText(key) {
  if (key === "queue") return "Marque ocorrências no painel Problemas para montar a fila.";
  if (key === "active") return "O DPy não encontrou smells neste arquivo.";
  return "Todos os agentes têm ocorrências neste arquivo.";
}

function occurrenceLabel(o) {
  const number = o.smell_type === "Magic number" ? o.occurrence_id.split(":")[3]?.split("#")[0] : null;
  return `${o.function_name} · linha ${o.line_start ?? "?"}${number ? ` (${number})` : ""}`;
}

function occurrenceIcon(id) {
  const status = statusOf(id);
  return status
    ? icon(STATUS_ICONS[status], `status-${status}`)
    : icon("codicon-circle-small", "idle-dot");
}

function queueRows(queue) {
  const p = state.job?.progress;
  return queue.map((id, i) => {
    const o = occurrenceOf(id);
    const live = p?.current === id && statusOf(id) === "running";
    const active = view.name === "timeline" && view.timelineId === id ? " active" : "";
    return el(
      "div",
      { class: `queue-row${active}`, title: `${id}\n${o?.details ?? ""}`, onclick: () => openTimeline(id) },
      el("span", { class: "position" }, String(i + 1)),
      occurrenceIcon(id),
      el(
        "span",
        { class: "queue-text" },
        el("span", { class: "label" }, o ? occurrenceLabel(o) : id),
        el("span", { class: "agent-line" }, icon("codicon-hubot"), agentOf(o?.smell_type)),
        live ? el("span", { class: "live" }, `tentativa ${p.attempt || 1} · ${p.stage ?? "preparando"}`) : null,
      ),
    );
  });
}

function agentGroup({ smell_type, agent }, occurrences) {
  const counts = {};
  for (const o of occurrences) {
    const status = statusOf(o.occurrence_id);
    if (status) counts[status] = (counts[status] ?? 0) + 1;
  }
  const key = `agent:${agent}`;
  const inUse = occurrences.some((o) => statusOf(o.occurrence_id));
  const details = el(
    "details",
    { class: "agent-group", open: sectionsOpen[key] ?? inUse },
    el(
      "summary",
      { class: "agent-title", title: `Cuida de: ${smell_type}` },
      icon("codicon-chevron-right", "chevron"),
      icon("codicon-hubot", "agent-icon"),
      el("span", { class: "agent-name-strong" }, agent),
      el(
        "span",
        { class: "counters" },
        Object.keys(counts).length
          ? COUNTERS.filter(([status]) => counts[status]).map(([status]) =>
              el("span", { class: `counter status-${status}` }, icon(STATUS_ICONS[status]), String(counts[status])),
            )
          : el("span", { class: "badge" }, String(occurrences.length)),
      ),
    ),
    occurrences.map((o) => {
      const id = o.occurrence_id;
      const active = view.name === "timeline" && view.timelineId === id ? " active" : "";
      return el(
        "div",
        { class: `agent-item${active}`, title: `${id}\n${o.details}`, onclick: () => openTimeline(id) },
        occurrenceIcon(id),
        el("span", { class: "label" }, occurrenceLabel(o)),
      );
    }),
  );
  return remembersToggle(details, key);
}

function idleAgent({ smell_type, agent }) {
  return el(
    "div",
    { class: "agent-idle", title: smell_type },
    icon("codicon-hubot"),
    el("span", {}, agent),
    el("span", { class: "smell-type" }, smell_type),
  );
}
