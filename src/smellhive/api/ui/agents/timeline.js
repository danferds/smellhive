import { api } from "../core/api.js";
import { el, fill, icon } from "../core/dom.js";
import { tokens } from "../core/format.js";
import { REASONS } from "../core/labels.js";
import { agentOf, occurrenceOf, state, view } from "../core/store.js";
import { renderTabs, showView } from "../editor/tabs.js";
import { log } from "../panel/output.js";

const STEPS = ["Baseline", "Raciocinando", "Aplicando", "Validando"];
const FAILED_AT = {
  no_output: "Raciocinando",
  snippet_not_found: "Aplicando",
  tests_weakened: "Aplicando",
  syntax_error: "Validando",
  tests_failed: "Validando",
  smell_not_removed: "Validando",
};
const STAGE_NOTES = {
  Restaurando: "restaurando os arquivos para a próxima tentativa",
  Revertendo: "revertendo: as tentativas acabaram",
};

export async function openTimeline(id) {
  view.timelineId = id;
  showView("timeline");
  await refreshTimeline();
}

export async function refreshTimeline() {
  const id = view.timelineId;
  if (!id) return;
  if (state.job) {
    try {
      const query = `occurrence_id=${encodeURIComponent(id)}`;
      state.attempts[id] = await api(`/refactor/${state.job.job_id}/attempts?${query}`);
    } catch (error) {
      log(`Não foi possível carregar as tentativas: ${error.message}`, "error");
    }
  }
  if (view.timelineId === id) renderTimeline(id);
}

function renderTimeline(id) {
  const o = occurrenceOf(id);
  const status = state.statuses[id];
  const attempts = state.attempts[id] ?? [];
  const outcome = state.job?.progress.outcomes.find((x) => x.occurrence_id === id);
  const empty = !state.job
    ? "Esta ocorrência ainda não foi refatorada. Escolha-a no painel Problemas e clique em Refatorar."
    : !(id in state.statuses)
      ? "Esta ocorrência não foi escolhida para esta execução."
      : status === "skipped"
        ? `Ignorada: a refatoração de ${outcome?.removed_by} removeu esta ocorrência.`
        : "Nenhuma tentativa terminou ainda.";
  fill(
    "timeline",
    el(
      "header",
      { class: "timeline-header" },
      el("h2", {}, id),
      el(
        "p",
        {},
        el("span", { class: "agent-chip" }, icon("codicon-hubot"), agentOf(o?.smell_type)),
        o?.details ? ` ${o.details}` : "",
      ),
    ),
    stepper(id),
    attempts.length ? attempts.map(attemptCard) : el("p", { class: "empty" }, empty),
  );
  renderTabs();
}

function stepper(id) {
  const status = state.statuses[id];
  const p = state.job?.progress;
  const live = status === "running" && p?.current === id;
  const reason = p?.outcomes.find((o) => o.occurrence_id === id)?.reason;
  const reached = live
    ? STEPS.indexOf(p.stage)
    : status === "resolved"
      ? STEPS.length
      : status === "unresolved"
        ? STEPS.indexOf(FAILED_AT[reason])
        : -1;
  const steps = STEPS.map((step, i) => {
    const kind = i < reached ? "done" : i === reached ? (live ? "active" : "failed") : "pending";
    return el("div", { class: `step ${kind}` }, el("span", { class: "dot" }), step);
  });
  const final = { resolved: "Resolvida", unresolved: "Não resolvida", skipped: "Ignorada" }[status];
  const note = live
    ? `tentativa ${p.attempt || 1}${STAGE_NOTES[p.stage] ? ` · ${STAGE_NOTES[p.stage]}` : ""}`
    : status === "unresolved" && FAILED_AT[reason]
      ? `a última tentativa parou em ${FAILED_AT[reason]}: ${REASONS[reason]}`
      : "";
  return el(
    "div",
    { class: "stepper" },
    ...steps.flatMap((step) => [step, icon("codicon-arrow-right", "arrow")]),
    el("div", { class: `step final ${status ?? "pending"}` }, el("span", { class: "dot" }), final ?? "Resultado"),
    note ? el("span", { class: `stage-note${live ? "" : " failed"}` }, note) : null,
  );
}

export function attemptCard(a) {
  const ok = !a.reason;
  const out = a.output;
  const block = (title, ...content) =>
    el("section", { class: "attempt-section" }, el("h4", {}, title), ...content);
  return el(
    "article",
    { class: `attempt ${ok ? "ok" : "failed"}` },
    el(
      "header",
      {},
      icon(ok ? "codicon-pass-filled" : "codicon-error"),
      el("strong", {}, `Tentativa ${a.attempt}`),
      el("span", {}, ok ? "sucesso" : REASONS[a.reason] ?? a.reason),
      el("span", { class: "tokens" }, `${tokens(a.tokens)} tokens`),
    ),
    a.tool_calls.length
      ? block("Ferramentas chamadas", el("div", { class: "chips" }, ...a.tool_calls.map((t) => el("code", { class: "chip" }, t))))
      : null,
    out ? block("Plano", el("p", { class: "plan" }, out.plan)) : null,
    out ? block(`Edições (${out.edits.length})`, ...out.edits.map(editBlock)) : null,
    out ? block("Justificativa", el("p", {}, out.justification)) : null,
    a.error ? block("Erro", el("pre", { class: "error" }, a.error)) : null,
  );
}

function editBlock(edit) {
  const lines = (text, mark) => text.replace(/\n$/, "").split("\n").map((line) => `${mark} ${line}`).join("\n");
  return el(
    "div",
    { class: "edit" },
    el("div", { class: "edit-file" }, icon("codicon-file-code"), edit.file),
    el("pre", { class: "code removed" }, lines(edit.old_code, "-")),
    el("pre", { class: "code added" }, lines(edit.new_code, "+")),
  );
}
