import { renderAgents } from "../agents/agents.js";
import { $, el, icon } from "../core/dom.js";
import { agentOf, occurrenceOf, state, view } from "../core/store.js";
import { closeDiff } from "./diff.js";

export function showView(name) {
  if (name === "editor") view.fileOpen = Boolean(state.file);
  view.name = openTabs().includes(name) ? name : null;
  $("welcome").hidden = view.name !== null;
  $("editor").hidden = view.name !== "editor";
  $("diff").hidden = view.name !== "diff";
  $("timeline").hidden = view.name !== "timeline";
  $("run").hidden = view.name !== "run";
  renderTabs();
  renderAgents();
}

function openTabs() {
  return [
    view.fileOpen && state.file ? "editor" : null,
    view.diffTitle ? "diff" : null,
    view.timelineId ? "timeline" : null,
    view.runId ? "run" : null,
  ].filter(Boolean);
}

function closeTab(name) {
  if (name === "editor") view.fileOpen = false;
  if (name === "diff") closeDiff();
  if (name === "timeline") view.timelineId = null;
  if (name === "run") view.runId = null;
  showView(view.name === name ? openTabs().at(-1) ?? null : view.name);
}

export function renderTabs() {
  const tabs = openTabs().map((name) => {
    if (name === "editor") {
      return tab(state.file.split("/").at(-1), "codicon-file-code", name, state.file);
    }
    if (name === "diff") return tab(view.diffTitle, "codicon-diff", name, "antes ↔ depois");
    if (name === "run") return tab(view.runTitle, "codicon-history", name, view.runId);
    const type = occurrenceOf(view.timelineId)?.smell_type;
    return tab(`${agentOf(type)} · ${view.timelineId}`, "codicon-hubot", name, "tentativas do agente");
  });
  $("tabs").replaceChildren(...tabs);
}

function tab(title, iconName, name, tooltip) {
  const active = view.name === name ? " active" : "";
  return el(
    "div",
    {
      class: `tab${active}`,
      role: "tab",
      title: tooltip,
      onclick: () => showView(name),
      onauxclick: (event) => event.button === 1 && closeTab(name),
    },
    icon(iconName),
    el("span", {}, title),
    el(
      "button",
      {
        class: "tab-close",
        title: "Fechar",
        onclick: (event) => {
          event.stopPropagation();
          closeTab(name);
        },
      },
      icon("codicon-close"),
    ),
  );
}
