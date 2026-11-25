import { renderAgents } from "../agents/agents.js";
import { openTimeline, refreshTimeline } from "../agents/timeline.js";
import { api, post } from "../core/api.js";
import { $ } from "../core/dom.js";
import { outcomeLine, progressText, summaryText } from "../core/format.js";
import { busy, fileItem, setStatus, statusItem } from "../core/status.js";
import { agentOf, jobRunning, occurrenceOf, state, view } from "../core/store.js";
import { log } from "../panel/output.js";
import { showPanel } from "../panel/panel.js";
import { renderProblems } from "../panel/problems.js";
import { renderResults } from "../panel/results.js";

export async function refactor() {
  const ids = state.analysis.occurrences
    .map((o) => o.occurrence_id)
    .filter((id) => state.selected.has(id));
  await busy("Enviando o pedido", async () => {
    const job = await api(
      "/refactor",
      post({
        repo_path: state.repo,
        target_file: state.file,
        occurrence_ids: ids,
        python: state.python || null,
      }),
    );
    state.job = job;
    state.seen = { run_id: null, total: 0, current: null, attempt: 0, outcomes: 0, attempts: 0, stage: null };
    state.statuses = Object.fromEntries(ids.map((id) => [id, "queued"]));
    state.attempts = {};
    Object.assign(view, { following: true, followed: null });
    $("output").replaceChildren();
    log(`Pedido ${job.job_id} na fila: ${ids.length} ocorrência(s) de ${state.file}.`);
    showPanel("output");
    renderProblems();
    setStatus("Na fila", "busy");
    poll();
  });
}

let pollTimer;
let polling = false;

export function schedule(delay) {
  clearTimeout(pollTimer);
  pollTimer = setTimeout(poll, delay);
}

async function poll() {
  if (polling) return;
  polling = true;
  try {
    state.job = await api(`/refactor/${state.job.job_id}`);
  } catch (error) {
    log(`Não foi possível consultar o pedido: ${error.message}`, "error");
    schedule(3000);
    return;
  } finally {
    polling = false;
  }
  track(state.job.progress);
  if (jobRunning()) {
    setStatus([fileItem(), statusItem(null, progressText(state.job))], "busy");
    schedule(1500);
  } else {
    await finish(state.job);
  }
}

function track(progress) {
  const seen = state.seen;
  if (progress.run_id && !seen.run_id) {
    log(`Execução ${progress.run_id} no branch ${progress.branch}.`);
    $("branch").textContent = progress.branch;
  }
  if (progress.total && !seen.total) log(`${progress.total} ocorrência(s) para refatorar.`);
  for (const outcome of progress.outcomes.slice(seen.outcomes)) {
    state.statuses[outcome.occurrence_id] = outcome.status;
    log(outcomeLine(outcome), outcome.status);
  }
  let followed = false;
  if (progress.current && progress.current !== seen.current) {
    state.statuses[progress.current] = "running";
    log(`▶ ${progress.current} → ${agentOf(occurrenceOf(progress.current)?.smell_type)}`);
    followed = follow(progress.current);
  }
  if (progress.current && progress.attempt && progress.attempt !== seen.attempt) {
    log(`   tentativa ${progress.attempt}`, "dim");
  }
  const changed =
    progress.attempts !== seen.attempts ||
    progress.stage !== seen.stage ||
    progress.current !== seen.current;
  Object.assign(seen, {
    run_id: progress.run_id,
    total: progress.total,
    current: progress.current,
    attempt: progress.attempt,
    outcomes: progress.outcomes.length,
    attempts: progress.attempts,
    stage: progress.stage,
  });
  renderProblems();
  renderAgents();
  if (changed && !followed) refreshTimeline();
}

function follow(id) {
  if (!view.following) return false;
  const watching =
    view.followed === null || (view.name === "timeline" && view.timelineId === view.followed);
  if (!watching) {
    view.following = false;
    return false;
  }
  view.followed = id;
  openTimeline(id);
  return true;
}

async function finish(job) {
  for (const [id, status] of Object.entries(state.statuses)) {
    if (status === "queued" || status === "running") delete state.statuses[id];
  }
  renderProblems();
  renderAgents();
  refreshTimeline();
  if (job.status === "failed") {
    log(`A execução falhou: ${job.error}`, "error");
    setStatus(`Falhou: ${job.error}`, "error");
    return;
  }
  const summary = job.summary;
  if (summary.status !== "complete") log(`Execução incompleta: ${summary.error}`, "error");
  log(`Fim: ${summaryText(summary)}.`);
  await busy("Carregando os resultados", async () => {
    renderResults(await api(`/refactor/${job.job_id}/results`));
    showPanel("results");
    setStatus(
      [fileItem(), statusItem(null, summaryText(summary))],
      summary.status === "complete" ? "" : "error",
    );
  });
}
