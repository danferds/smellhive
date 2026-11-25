import { view } from "../core/store.js";
import { diffEditor } from "./monaco.js";
import { showView } from "./tabs.js";

let diffModels = [];

export function openDiff(outcome, change) {
  const old = diffModels;
  diffModels = [
    monaco.editor.createModel(change.before, "python"),
    monaco.editor.createModel(change.after, "python"),
  ];
  diffEditor.setModel({ original: diffModels[0], modified: diffModels[1] });
  old.forEach((model) => model.dispose());
  view.diffTitle = `${change.path.split("/").at(-1)} · ${outcome.occurrence_id}`;
  showView("diff");
}

export function closeDiff() {
  view.diffTitle = null;
  diffEditor.setModel(null);
  diffModels.forEach((model) => model.dispose());
  diffModels = [];
}
