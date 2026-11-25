import { $ } from "../core/dom.js";
import { DRACULA } from "./dracula.js";

const MONACO = "https://cdn.jsdelivr.net/npm/monaco-editor@0.52.2/min";

export let editor;
export let glyphs;
export let diffEditor;

window.MonacoEnvironment = {
  getWorkerUrl: () =>
    "data:text/javascript;charset=utf-8," +
    encodeURIComponent(
      `self.MonacoEnvironment = { baseUrl: "${MONACO}/" };` +
        `importScripts("${MONACO}/vs/base/worker/workerMain.js");`,
    ),
};
require.config({ paths: { vs: `${MONACO}/vs` } });
export const monacoReady = new Promise((resolve) => require(["vs/editor/editor.main"], resolve)).then(
  () => {
    monaco.editor.defineTheme("dracula", DRACULA);
    const options = {
      theme: "dracula",
      readOnly: true,
      automaticLayout: true,
      fontFamily: "'Cascadia Code', Consolas, monospace",
      fontSize: 13,
      scrollBeyondLastLine: false,
    };
    editor = monaco.editor.create($("editor"), { ...options, glyphMargin: true });
    glyphs = editor.createDecorationsCollection();
    diffEditor = monaco.editor.createDiffEditor($("diff"), options);
  },
);
