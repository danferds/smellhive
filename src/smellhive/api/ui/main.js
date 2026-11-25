import { loadAgents, showSidebar } from "./agents/agents.js";
import { $, el } from "./core/dom.js";
import { jobRunning, recall, state } from "./core/store.js";
import { showView } from "./editor/tabs.js";
import { browse, choose, picker } from "./explorer/picker.js";
import { openRepository, rememberTypedPython, showPythonHint, typedPythons } from "./explorer/repository.js";
import { showPanel } from "./panel/panel.js";
import { renderProblems } from "./panel/problems.js";
import { renderTests } from "./panel/tests.js";
import { refactor, schedule } from "./run/refactor.js";
import { refreshRuns, startRunsPolling } from "./runs/runs.js";

for (const button of document.querySelectorAll(".activitybar [data-view]")) {
  button.addEventListener("click", () => {
    showSidebar(button.dataset.view);
    if (button.dataset.view === "runs") refreshRuns();
  });
}

$("open-form").addEventListener("keydown", (event) => {
  if (event.key !== "Enter") return;
  event.preventDefault();
  openRepository();
});
$("repo").value = recall("repo");
$("repo").addEventListener("input", () => {
  $("python").value = typedPythons()[$("repo").value.trim()] ?? "";
  showPythonHint("", "");
});
$("python").addEventListener("input", () => {
  state.python = $("python").value.trim();
  rememberTypedPython($("repo").value.trim(), state.python);
  showPythonHint("", "");
});
$("refactor").addEventListener("click", refactor);
$("browse").addEventListener("click", () => {
  $("picker").showModal();
  browse($("repo").value.trim());
});
$("picker-path").addEventListener("keydown", (event) => {
  if (event.key !== "Enter") return;
  event.preventDefault();
  browse($("picker-path").value.trim());
});
$("picker-open").addEventListener("click", () => choose(picker.current.path));
$("picker-cancel").addEventListener("click", () => $("picker").close());
for (const button of document.querySelectorAll(".panel-tabs [data-panel]")) {
  button.addEventListener("click", () => showPanel(button.dataset.panel));
}

document.addEventListener("visibilitychange", () => {
  if (!document.hidden && jobRunning()) schedule(0);
});

showView(null);
renderProblems();
renderTests();
$("results").replaceChildren(el("p", { class: "empty" }, "Nenhuma refatoração ainda."));
loadAgents();
startRunsPolling();
if ($("repo").value) openRepository(recall("file"));
