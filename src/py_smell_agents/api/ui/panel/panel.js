export function showPanel(name) {
  for (const button of document.querySelectorAll(".panel-tabs [data-panel]")) {
    button.classList.toggle("active", button.dataset.panel === name);
  }
  for (const panel of document.querySelectorAll(".panel-view")) panel.hidden = panel.id !== name;
}
