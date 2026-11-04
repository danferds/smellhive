import { $, el, fill, icon } from "../core/dom.js";
import { TEST_ICONS } from "../core/labels.js";
import { state } from "../core/store.js";

export function testCounts(outcomes) {
  const values = Object.values(outcomes);
  return {
    passed: values.filter((v) => v === "passed").length,
    failed: values.filter((v) => v === "failed" || v === "error").length,
  };
}

function testsNotice(tests) {
  if (tests.problem) {
    return el(
      "p",
      { class: "tests-notice blocked" },
      icon("codicon-error"),
      el("span", {}, `Refatoração bloqueada. ${tests.problem}`),
    );
  }
  if (!tests.uncollected.length) return null;
  return el(
    "p",
    { class: "tests-notice" },
    icon("codicon-warning"),
    el(
      "span",
      {},
      `Estes módulos de teste não rodaram (erro de coleta): ${tests.uncollected.join(", ")}. ` +
        "Os outros testes ainda validam a refatoração.",
    ),
  );
}

export function renderTests() {
  const tests = state.analysis?.tests;
  if (!tests) {
    $("tests").replaceChildren(el("p", { class: "empty" }, "Abra um arquivo para ver os testes."));
    return;
  }
  if (!tests.files.length) {
    fill("tests", testsNotice(tests));
    return;
  }
  const counts = testCounts(tests.outcomes);
  const notice = testsNotice(tests);
  fill(
    "tests",
    notice,
    el(
      "p",
      { class: "tests-summary" },
      `${counts.passed} passaram, ${counts.failed} falharam, antes da refatoração · `,
      ...tests.files.map((f, i) => [i ? ", " : "", el("code", {}, f)]),
    ),
    ...Object.entries(tests.outcomes).map(([name, outcome]) =>
      el(
        "div",
        { class: `test test-${outcome}`, title: outcome },
        icon(TEST_ICONS[outcome] ?? "codicon-circle-large-outline"),
        el("span", {}, name),
      ),
    ),
    counts.failed || notice
      ? el("details", {}, el("summary", {}, "Saída do pytest"), el("pre", {}, tests.output))
      : null,
  );
}
