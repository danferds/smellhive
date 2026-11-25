import { api } from "../core/api.js";
import { $, el, icon } from "../core/dom.js";
import { openRepository, recentRepos } from "./repository.js";

export const picker = { current: null };

export async function browse(path) {
  try {
    const list = await api(`/folders?path=${encodeURIComponent(path)}`);
    picker.current = list;
    $("picker-path").value = list.path ?? "";
    renderPicker(list);
  } catch (error) {
    $("picker-hint").textContent = error.message;
  }
}

function renderPicker(list) {
  const items = [];
  if (list.path === null) {
    for (const repo of recentRepos()) {
      items.push(pickerItem(repo, "codicon-history", () => choose(repo), true, "recente"));
    }
    list.folders.forEach((f, i) =>
      items.push(pickerItem(f.name, i === 0 ? "codicon-home" : "codicon-server", () => browse(f.path))),
    );
  } else {
    items.push(pickerItem("..", "codicon-arrow-up", () => browse(list.parent ?? "")));
    for (const f of list.folders) {
      const open = () => browse(f.path);
      items.push(pickerItem(f.name, f.is_repo ? "codicon-repo" : "codicon-folder", open, f.is_repo, f.is_repo ? "repositório git" : ""));
    }
  }
  $("picker-list").replaceChildren(...items);
  $("picker-open").disabled = !list.is_repo;
  $("picker-hint").textContent =
    list.path === null
      ? "Escolha um repositório recente, a pasta pessoal ou um disco."
      : list.is_repo
        ? "Esta pasta é um repositório git."
        : "Entre numa pasta marcada como repositório git.";
}

function pickerItem(label, iconName, onclick, repo = false, note = "") {
  return el(
    "button",
    { type: "button", class: `picker-item${repo ? " repo" : ""}`, onclick },
    icon(iconName),
    el("span", {}, label),
    note ? el("span", { class: "note" }, note) : null,
  );
}

export function choose(path) {
  $("picker").close();
  $("repo").value = path;
  openRepository();
}
