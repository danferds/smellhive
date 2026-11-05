import { el, icon } from "../core/dom.js";

export function showPanel(name) {
  for (const button of document.querySelectorAll(".panel-tabs [data-panel]")) {
    button.classList.toggle("active", button.dataset.panel === name);
  }
  for (const panel of document.querySelectorAll(".panel-view")) panel.hidden = panel.id !== name;
}

export function notice(text, blocked = false) {
  return el(
    "p",
    { class: `notice${blocked ? " blocked" : ""}` },
    icon(blocked ? "codicon-error" : "codicon-warning"),
    el("span", {}, blocked ? `Refatoração bloqueada. ${text}` : text),
  );
}
