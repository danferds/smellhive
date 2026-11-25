import { openTimeline } from "../agents/timeline.js";
import { el, fill, icon } from "../core/dom.js";
import { duration, summaryText, tokens } from "../core/format.js";
import { REASONS, STATUS, STATUS_ICONS } from "../core/labels.js";
import { agentOf } from "../core/store.js";
import { openDiff } from "../editor/diff.js";

export function renderResults(results) {
  const summary = results.summary;
  const header = ["Ocorrência", "Agente", "Status", "Tentativas", "Motivos das falhas", "Testes", "Tokens", "Tempo", "Smells novos", "Diff"];
  const rows = results.occurrences.map(({ outcome: o, changes }) => {
    const counts = {};
    for (const reason of o.attempt_reasons.filter(Boolean)) counts[reason] = (counts[reason] ?? 0) + 1;
    const reasons = Object.entries(counts).map(
      ([reason, n]) => `${REASONS[reason] ?? reason}${n > 1 ? ` ×${n}` : ""}`,
    );
    const smells = Object.entries(o.smells_introduced).map(([t, n]) => `${t} (+${n})`);
    return el(
      "tr",
      {
        class: changes.length ? "clickable" : null,
        onclick: changes.length ? () => openDiff(o, changes[0]) : null,
      },
      el("td", {}, icon(STATUS_ICONS[o.status], `status-${o.status}`), " ", o.occurrence_id),
      el(
        "td",
        {},
        el(
          "button",
          {
            class: "link",
            title: "Ver as tentativas do agente",
            onclick: (event) => {
              event.stopPropagation();
              openTimeline(o.occurrence_id);
            },
          },
          icon("codicon-hubot"),
          agentOf(o.smell_type),
        ),
      ),
      el("td", {}, STATUS[o.status]),
      el("td", { class: "num" }, String(o.attempts)),
      el("td", { class: "reasons", title: o.last_error || null }, reasons.join(", ") || "—"),
      el("td", { class: "num" }, o.tests ? `${o.tests.passed}/${o.tests.selected}` : "—"),
      el("td", { class: "num", title: `entrada ${o.tokens.input}, saída ${o.tokens.output}` }, tokens(o.tokens)),
      el("td", { class: "num" }, duration(o.duration_s)),
      el("td", {}, smells.join(", ") || "—"),
      el(
        "td",
        {},
        ...changes.map((change) =>
          el(
            "button",
            {
              class: "link",
              onclick: (event) => {
                event.stopPropagation();
                openDiff(o, change);
              },
            },
            icon("codicon-diff"),
            change.path.split("/").at(-1),
          ),
        ),
      ),
    );
  });
  fill(
    "results",
    summary
      ? el(
          "p",
          { class: "results-summary" },
          `${summaryText(summary)} · as mudanças estão no branch `,
          el("code", {}, summary.branch),
          "; o arquivo original não foi alterado.",
        )
      : null,
    el(
      "table",
      {},
      el("thead", {}, el("tr", {}, ...header.map((h) => el("th", {}, h)))),
      el("tbody", {}, ...rows),
    ),
  );
}
