import { api } from "../core/api.js";
import { $ } from "../core/dom.js";
import { busy, setStatus } from "../core/status.js";
import { remember, state } from "../core/store.js";
import { openFile, renderTree } from "./tree.js";

export async function openRepository(reopen = "") {
  state.repo = $("repo").value.trim();
  if (!state.repo) return;
  remember("repo", state.repo);
  let files = [];
  await busy(`Abrindo ${state.repo}`, async () => {
    ({ files } = await api(`/files?repo_path=${encodeURIComponent(state.repo)}`));
    renderTree(files);
    remember("recent", JSON.stringify([state.repo, ...recentRepos().filter((r) => r !== state.repo)].slice(0, 6)));
    await detectPython();
    setStatus(`${files.length} arquivos Python em ${state.repo}`);
  });
  if (files.includes(reopen)) await openFile(reopen);
}

async function detectPython() {
  const typed = typedPythons()[state.repo];
  if (typed) {
    $("python").value = state.python = typed;
    showPythonHint("", "");
    return;
  }
  const env = await api(`/python?repo_path=${encodeURIComponent(state.repo)}`);
  $("python").value = state.python = env.python ?? "";
  showPythonHint(env.message, env.python ? "ok" : "warn");
}

export function typedPythons() {
  try {
    return JSON.parse(localStorage.getItem("pythonByRepo")) || {};
  } catch {
    return {};
  }
}

export function rememberTypedPython(repo, python) {
  const typed = typedPythons();
  if (python) typed[repo] = python;
  else delete typed[repo];
  remember("pythonByRepo", JSON.stringify(typed));
}

export function showPythonHint(text, kind) {
  $("python-hint").textContent = text;
  $("python-hint").className = `field-hint ${kind}`;
}

export function recentRepos() {
  try {
    return JSON.parse(localStorage.getItem("recent")) || [];
  } catch {
    return [];
  }
}
