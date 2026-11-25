import { $, el, fill, icon } from "./dom.js";
import { state } from "./store.js";
import { log } from "../panel/output.js";

export function setStatus(text, kind = "") {
  const symbol =
    kind === "busy"
      ? icon("codicon-loading", "codicon-modifier-spin")
      : kind === "error"
        ? icon("codicon-error")
        : null;
  fill("status", symbol, text);
  $("statusbar").className = `statusbar ${kind}`;
}

export const statusItem = (name, text) => el("span", { class: "status-item" }, name && icon(name), text);
export const fileItem = () => statusItem("codicon-file-code", state.file);

export async function busy(text, task) {
  setStatus(text, "busy");
  try {
    await task();
  } catch (error) {
    setStatus(error.message, "error");
    log(error.message, "error");
  }
}
