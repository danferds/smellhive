import { api, post } from "../core/api.js";
import { $, el, icon } from "../core/dom.js";
import { busy, fileItem, setStatus, statusItem } from "../core/status.js";
import { jobRunning, remember, state, view } from "../core/store.js";
import { monacoReady } from "../editor/monaco.js";
import { showSource } from "../editor/source.js";
import { showPanel } from "../panel/panel.js";
import { renderProblems } from "../panel/problems.js";
import { renderTests, testCounts } from "../panel/tests.js";

export function renderTree(files) {
  const root = {};
  for (const path of files) {
    const parts = path.split("/");
    let node = root;
    for (const part of parts.slice(0, -1)) node = node[part] ??= {};
    node[parts.at(-1)] = path;
  }
  $("tree").replaceChildren(...treeNodes(root, 0));
}

function treeNodes(node, depth) {
  const isFile = (value) => typeof value === "string";
  const entries = Object.entries(node).sort(
    ([a, x], [b, y]) => isFile(x) - isFile(y) || a.localeCompare(b),
  );
  const indent = `padding-left: ${8 + depth * 12}px`;
  return entries.map(([name, value]) =>
    isFile(value)
      ? el(
          "div",
          { class: "tree-item file", style: indent, "data-path": value, onclick: () => openFile(value) },
          icon("codicon-file-code"),
          el("span", {}, name),
        )
      : el(
          "details",
          { class: "tree-folder" },
          el("summary", { class: "tree-item", style: indent }, icon("codicon-chevron-right", "chevron"), el("span", {}, name)),
          ...treeNodes(value, depth + 1),
        ),
  );
}

export async function openFile(path) {
  if (jobRunning()) {
    setStatus("Espere a refatoração em andamento terminar.", "error");
    return;
  }
  for (const item of document.querySelectorAll(".tree-item.file")) {
    const active = item.dataset.path === path;
    item.classList.toggle("active", active);
    for (let folder = item.closest("details"); active && folder; folder = folder.parentElement.closest("details")) {
      folder.open = true;
    }
  }
  remember("file", path);
  await busy(`Analisando ${path}: DPy e testes relacionados`, async () => {
    const analysis = await api(
      "/analysis",
      post({ repo_path: state.repo, target_file: path, python: state.python || null }),
    );
    Object.assign(state, {
      file: path,
      analysis,
      selected: new Set(analysis.occurrences.map((o) => o.occurrence_id)),
      job: null,
      statuses: {},
      attempts: {},
    });
    view.diffTitle = null;
    view.timelineId = null;
    await monacoReady;
    showSource();
    renderProblems();
    renderTests();
    $("results").replaceChildren(el("p", { class: "empty" }, "Nenhuma refatoração ainda."));
    showPanel(analysis.tests.problem ? "tests" : "problems");
    const tests = testCounts(analysis.tests.outcomes);
    setStatus([
      fileItem(),
      statusItem("codicon-warning", `${analysis.occurrences.length} ocorrências`),
      statusItem("codicon-pass", `${tests.passed} testes passaram`),
      statusItem("codicon-error", `${tests.failed} falharam`),
    ]);
  });
}
