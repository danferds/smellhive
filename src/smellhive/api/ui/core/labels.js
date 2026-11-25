export const STATUS = { resolved: "resolvida", unresolved: "não resolvida", skipped: "ignorada" };
export const REASONS = {
  tests_failed: "testes falharam",
  smell_not_removed: "smell não removido",
  syntax_error: "erro de sintaxe",
  snippet_not_found: "trecho não encontrado",
  tests_weakened: "testes enfraquecidos",
  no_output: "sem resposta",
  removed_by_other_occurrence: "removida por outra",
};
export const STATUS_ICONS = {
  queued: "codicon-circle-large-outline",
  running: "codicon-loading codicon-modifier-spin",
  resolved: "codicon-pass-filled",
  unresolved: "codicon-error",
  skipped: "codicon-circle-slash",
};
export const TEST_ICONS = {
  passed: "codicon-pass-filled",
  failed: "codicon-error",
  error: "codicon-error",
  skipped: "codicon-circle-slash",
};
