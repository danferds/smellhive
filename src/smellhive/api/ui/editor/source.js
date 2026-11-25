import { state } from "../core/store.js";
import { editor, glyphs } from "./monaco.js";
import { showView } from "./tabs.js";

let sourceModel;

export function showSource() {
  const old = sourceModel;
  sourceModel = monaco.editor.createModel(state.analysis.source, "python");
  editor.setModel(sourceModel);
  old?.dispose();
  updateMarkers();
  showView("editor");
}

export function updateMarkers() {
  if (!sourceModel) return;
  const last = sourceModel.getLineCount();
  const markers = state.analysis.occurrences.map((o) => {
    const start = Math.min(o.line_start || 1, last);
    const end = Math.min(o.line_end || start, last);
    return {
      startLineNumber: start,
      endLineNumber: end,
      startColumn: sourceModel.getLineFirstNonWhitespaceColumn(start) || 1,
      endColumn: sourceModel.getLineMaxColumn(end),
      message: `${o.smell_type}: ${o.details}`,
      severity: state.selected.has(o.occurrence_id)
        ? monaco.MarkerSeverity.Error
        : monaco.MarkerSeverity.Warning,
      source: "DPy",
      code: o.occurrence_id,
    };
  });
  monaco.editor.setModelMarkers(sourceModel, "dpy", markers);
  glyphs.set(
    markers.map((marker) => ({
      range: new monaco.Range(marker.startLineNumber, 1, marker.startLineNumber, 1),
      options: {
        glyphMarginClassName: `codicon codicon-warning smell-glyph${
          marker.severity === monaco.MarkerSeverity.Error ? " selected" : ""
        }`,
        glyphMarginHoverMessage: { value: marker.message },
      },
    })),
  );
}

export function reveal(occurrence) {
  if (!editor || !sourceModel) return;
  showView("editor");
  const line = Math.min(occurrence.line_start || 1, sourceModel.getLineCount());
  editor.revealLineInCenter(line);
  editor.setSelection(new monaco.Range(line, 1, line, sourceModel.getLineMaxColumn(line)));
  editor.focus();
}
