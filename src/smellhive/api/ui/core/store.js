export const state = {
  repo: "",
  python: "",
  file: null,
  analysis: null,
  selected: new Set(),
  job: null,
  seen: null,
  statuses: {},
  agents: [],
  attempts: {},
};
export const view = {
  name: null,
  fileOpen: false,
  diffTitle: null,
  timelineId: null,
  runId: null,
  runTitle: null,
  following: false,
  followed: null,
};

export function remember(key, value) {
  try {
    localStorage.setItem(key, value);
  } catch {}
}

export function recall(key) {
  const fromLink = new URLSearchParams(location.search).get(key);
  if (fromLink !== null) return fromLink;
  try {
    return localStorage.getItem(key) || "";
  } catch {
    return "";
  }
}

export const jobRunning = () => ["queued", "running"].includes(state.job?.status);

export const agentOf = (smellType) =>
  state.agents.find((a) => a.smell_type === smellType)?.agent ?? smellType ?? "agente";

export function occurrenceOf(id) {
  return (
    state.analysis?.occurrences.find((o) => o.occurrence_id === id) ??
    state.job?.progress.outcomes.find((o) => o.occurrence_id === id)
  );
}
