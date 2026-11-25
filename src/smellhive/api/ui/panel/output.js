import { $, el } from "../core/dom.js";

export function log(text, kind = "") {
  const time = new Date().toLocaleTimeString("pt-BR");
  $("output").append(el("div", { class: `log ${kind}` }, el("span", { class: "time" }, time), text));
  $("output").scrollTop = $("output").scrollHeight;
}
