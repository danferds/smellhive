"""Subcomando opencode: a condição de comparação da QP3."""

import json
import os
import signal
import subprocess
import sys
import tempfile
import time
from collections import Counter
from collections.abc import Callable, Sequence
from pathlib import Path

from pydantic import BaseModel, Field

from py_smell_agents.agents.prompts import qualified_name
from py_smell_agents.analysis.smell_detector import MODULE_SCOPE, detect_occurrences
from py_smell_agents.config import max_output_tokens, provider_preference
from py_smell_agents.contracts import (
    Occurrence,
    Reason,
    RunStatus,
    TokenUsage,
    utc_now,
)
from py_smell_agents.experiment.removal import removed_occurrences
from py_smell_agents.experiment.selection import (
    REPETITIONS,
    Project,
    Target,
    completed_runs,
    open_project,
)
from py_smell_agents.project_index import find_related_tests, is_test_file
from py_smell_agents.transformation.edit_guard import weakened_tests
from py_smell_agents.transformation.targeted_test_runner import (
    SECRET_PREFIXES,
    TestBaseline,
    baseline_problem,
    broken_tests,
    run_tests,
)
from py_smell_agents.transformation.validation import check_syntax
from py_smell_agents.workspace_manager import WorkspaceManager

CONDITION = "opencode"
DEFAULT_TIMEOUT = 1800
LOG_TAIL_CHARS = 200_000
NOT_COMMITTED = {".opencode", "__pycache__", ".pytest_cache", ".ruff_cache"}

PROMPT = """Refactor the file {file} to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

{smells}

Only these occurrences are in scope. Edit the files in this repository directly.
"""


class OpenCodeOutcome(BaseModel):
    """Uma linha do occurrence_outcomes_run-<n>.jsonl do OpenCode."""

    run_id: str
    target_file: str
    occurrence_id: str
    smell_type: str
    function_name: str
    line: int | None
    status: str  # resolved ou unresolved
    reason: Reason | None = None
    syntax_ok: bool
    tests_ok: bool | None = None  # None: não avaliado (erro de sintaxe)
    smell_removed: bool | None = None
    files_changed: list[str] = []
    model: str
    temperature: float
    timestamp: str = Field(default_factory=utc_now)


class OpenCodeSummary(BaseModel):
    """Conteúdo do summary_run-<n>.json do OpenCode."""

    run_id: str
    target_file: str
    branch: str
    base_commit: str
    status: RunStatus = "incomplete"
    error: str | None = None
    occurrence_ids: list[str]
    model: str
    provider: str | None = None
    reasoning_effort: str | None = None
    max_tokens: int | None = None
    temperature: float
    opencode_version: str
    timeout_s: int
    timed_out: bool = False
    exit_code: int | None = None
    syntax_ok: bool | None = None
    tests_ok: bool | None = None
    final_valid: bool | None = None  # o arquivo final compila e passa nos testes
    files_changed: list[str] = []
    outcomes: dict[str, int] = {}
    tokens: TokenUsage | None = None  # da sessão exportada
    started_at: str = Field(default_factory=utc_now)
    finished_at: str | None = None
    duration_s: float | None = None


def render_prompt(target_file: str, occurrences: list[Occurrence]) -> str:
    items = []
    for number, o in enumerate(occurrences, 1):
        single = o.line_end in (None, o.line_start)
        lines = f"{o.line_start}" if single else f"{o.line_start}-{o.line_end}"
        items.append(
            f"{number}. {o.smell_type}\n"
            f"   - DPy: {o.details}\n"
            f"   - scope: {_scope(o)}\n"
            f"   - {'line' if single else 'lines'}: {lines}"
        )
    return PROMPT.format(file=target_file, smells="\n\n".join(items))


def session_tokens(session: dict) -> TokenUsage | None:
    total, found = TokenUsage(), False
    for message in session.get("messages", []):
        tokens = (message.get("info") or {}).get("tokens")
        if not tokens:
            continue
        cache = tokens.get("cache") or {}
        found = True
        total += TokenUsage(
            input=tokens.get("input", 0) + cache.get("read", 0) + cache.get("write", 0),
            output=tokens.get("output", 0) + tokens.get("reasoning", 0),
        )
    return total if found else None


def opencode_config(
    model: str,
    temperature: float,
    provider: str | None = None,
    reasoning_effort: str | None = None,
) -> dict:
    """Configuração da execução. Os subagentes ficam desligados (agente único);
    a web também. Com provider, só esse provedor do OpenRouter atende o modelo;
    com reasoning_effort, o modelo raciocina com esse esforço."""
    config = {
        "$schema": "https://opencode.ai/config.json",
        "model": model,
        "small_model": model,
        "autoupdate": False,
        "snapshot": False,
        "formatter": False,
        "lsp": False,
        "permission": {
            "task": "deny",
            "webfetch": "deny",
            "websearch": "deny",
            "question": "deny",
            "external_directory": "deny",
        },
        "agent": {"build": {"temperature": temperature}},
    }
    options = {}
    if preference := provider_preference(provider):
        options["provider"] = preference
    if reasoning_effort:
        options["reasoning"] = {"effort": reasoning_effort}
    if options:
        source, _, name = model.partition("/")
        config["provider"] = {source: {"models": {name: {"options": options}}}}
    return config


def default_model() -> str | None:
    """O modelo do sistema (LLM_MODEL do .env), pelo provedor OpenRouter."""
    model = os.getenv("LLM_MODEL")
    return f"openrouter/{model}" if model else None


def pinned_provider(model: str) -> str | None:
    """O LLM_PROVIDER do .env, que só vale para os modelos do OpenRouter."""
    return _openrouter_setting(model, "LLM_PROVIDER")


def reasoning_effort(model: str) -> str | None:
    """O LLM_REASONING_EFFORT do .env, o mesmo esforço de raciocínio do
    multiagente; só vale para os modelos do OpenRouter."""
    return _openrouter_setting(model, "LLM_REASONING_EFFORT")


def _openrouter_setting(model: str, name: str) -> str | None:
    if not model.startswith("openrouter/"):
        return None
    return os.getenv(name) or None


def run_opencode(
    targets: list[Target],
    projects_dir: str | Path,
    output: str | Path,
    model: str,
    repetitions: int = REPETITIONS,
    temperature: float = 0.0,
    timeout: int = DEFAULT_TIMEOUT,
    command: Sequence[str] = ("opencode",),
    export_session: bool = True,
    log: Callable[[str], None] = print,
) -> int:
    version = _version(command)
    failures = 0
    for target in targets:
        try:
            project = open_project(projects_dir, target.project, target.commit)
        except ValueError as e:
            log(f"{target.project}/{target.file}: {e}")
            failures += 1
            continue
        directory = target.runs_dir(output, CONDITION)
        done = len(completed_runs(directory, target.occurrence_ids))
        for _ in range(done, repetitions):
            runner = OpenCodeRun(
                project,
                target,
                directory,
                model,
                temperature,
                timeout,
                command,
                version,
                export_session,
            )
            try:
                summary = runner.run()
            except Exception as e:
                log(f"{target.project}/{target.file}: {type(e).__name__}: {e}")
                failures += 1
                break
            log(_describe(summary))
            if summary.status != "complete":
                failures += 1
                break
    return failures


class OpenCodeRun:
    """Uma execução do OpenCode sobre um arquivo, avaliada no fim."""

    def __init__(
        self,
        project: Project,
        target: Target,
        directory: Path,
        model: str,
        temperature: float,
        timeout: int,
        command: Sequence[str],
        version: str,
        export_session: bool,
    ):
        self.project = project
        self.target = target
        self.directory = Path(directory)
        self.model = model
        self.temperature = temperature
        self.timeout = timeout
        self.command = list(command)
        self.version = version
        self.export_session = export_session
        self.provider = pinned_provider(model)
        self.reasoning_effort = reasoning_effort(model)
        self.max_tokens = max_output_tokens()

    def run(self) -> OpenCodeSummary:
        started = time.monotonic()
        workspace = WorkspaceManager.create(
            self.project.repo, self.target.file, prefix=CONDITION
        )
        self.workspace = workspace
        self.n = workspace.run
        self.summary = OpenCodeSummary(
            run_id=f"{self.project.name}/{workspace.module}/run-{workspace.run}",
            target_file=self.target.file,
            branch=workspace.branch,
            base_commit=workspace.head(),
            occurrence_ids=list(self.target.occurrence_ids),
            model=self.model,
            provider=self.provider,
            reasoning_effort=self.reasoning_effort,
            max_tokens=self.max_tokens,
            temperature=self.temperature,
            opencode_version=self.version,
            timeout_s=self.timeout,
        )
        self._write_summary()
        self._path("occurrence_outcomes_run-{n}.jsonl").unlink(missing_ok=True)
        try:
            self._execute()
        except Exception as e:
            self.summary.error = f"{type(e).__name__}: {e}"
        finally:
            workspace.remove()
            self.summary.finished_at = utc_now()
            self.summary.duration_s = round(time.monotonic() - started, 2)
            self._write_summary()
        return self.summary

    def _execute(self) -> None:
        root, target_file = self.workspace.path, self.target.file
        before = detect_occurrences(root, target_file)
        chosen = [o for o in before if o.occurrence_id in self.target.occurrence_ids]
        missing = set(self.target.occurrence_ids) - {o.occurrence_id for o in chosen}
        if missing:
            names = ", ".join(sorted(missing))
            raise ValueError(f"Ocorrências não encontradas: {names}")

        related = find_related_tests(root, [target_file])
        start = run_tests(root, related, self.project.python)
        if problem := baseline_problem(target_file, start):
            raise RuntimeError(problem)
        baseline = TestBaseline(
            self.workspace, self.project.python, related, start.outcomes
        )

        prompt = render_prompt(target_file, chosen)
        self._path("prompt_run-{n}.md").write_text(prompt, encoding="utf-8")
        with tempfile.TemporaryDirectory(prefix="opencode-") as tmp:
            env = self._environment(Path(tmp))
            exit_code, timed_out, output = _run(
                [*self.command, "run", "--model", self.model, "--auto", prompt],
                root,
                env,
                self.timeout,
            )
            self._path("opencode_run-{n}.log").write_text(
                output[-LOG_TAIL_CHARS:], encoding="utf-8"
            )
            if self.export_session:
                self._export(env)
        self.summary.exit_code, self.summary.timed_out = exit_code, timed_out
        if exit_code != 0 and not timed_out:
            last = (output.strip().splitlines() or ["(sem saída)"])[-1]
            raise RuntimeError(f"o OpenCode terminou com o código {exit_code}: {last}")

        self._evaluate(chosen, before, baseline)

    def _evaluate(
        self, chosen: list[Occurrence], before: list[Occurrence], baseline: TestBaseline
    ) -> None:
        """Avalia o estado final com os critérios do sistema e faz o commit."""
        root, target_file = self.workspace.path, self.target.file
        changed = [f for f in self.workspace.changed_files() if _committed(f)]
        sources = [f for f in changed if f.endswith(".py") and (root / f).is_file()]

        syntax_ok = check_syntax(root, sources) is None
        tests_ok = weakened = broken = None
        removed: set[str] = set()
        if syntax_ok:
            weakened = self._weakened_tests(sources)
            selected = find_related_tests(root, [target_file, *sources])
            baseline.ensure(selected)
            files = sorted(baseline.files | set(selected))
            after = run_tests(root, files, self.project.python)
            broken = broken_tests(baseline, after)
            tests_ok = not broken and not weakened
            current = (
                detect_occurrences(root, target_file)
                if (root / target_file).is_file()
                else []
            )
            removed = removed_occurrences(chosen, before, current)

        if changed:
            self.workspace.commit(f"OpenCode {self.summary.run_id}", changed)

        problem = None
        if not syntax_ok:
            problem = "syntax_error"
        elif weakened:
            problem = "tests_weakened"
        elif broken:
            problem = "tests_failed"
        outcomes = []
        for o in chosen:
            gone = o.occurrence_id in removed
            outcomes.append(
                OpenCodeOutcome(
                    run_id=self.summary.run_id,
                    target_file=target_file,
                    occurrence_id=o.occurrence_id,
                    smell_type=o.smell_type,
                    function_name=o.function_name,
                    line=o.line_start,
                    status="resolved" if gone and not problem else "unresolved",
                    reason=problem or (None if gone else "smell_not_removed"),
                    syntax_ok=syntax_ok,
                    tests_ok=tests_ok,
                    smell_removed=gone if syntax_ok else None,
                    files_changed=changed,
                    model=self.model,
                    temperature=self.temperature,
                )
            )
        with self._path("occurrence_outcomes_run-{n}.jsonl").open(
            "w", encoding="utf-8"
        ) as f:
            for outcome in outcomes:
                f.write(outcome.model_dump_json(exclude_none=True) + "\n")

        self.summary.status = "complete"
        self.summary.syntax_ok, self.summary.tests_ok = syntax_ok, tests_ok
        self.summary.final_valid = bool(syntax_ok and tests_ok)
        self.summary.files_changed = changed
        self.summary.outcomes = dict(Counter(o.status for o in outcomes))

    def _weakened_tests(self, sources: list[str]) -> list[str]:
        problems = []
        for file in sources:
            if not is_test_file(Path(file)):
                continue
            original = _git_show(self.workspace.path, file)
            if original is None:
                continue
            after = (self.workspace.path / file).read_text(encoding="utf-8")
            problems += [f"{file}: {p}" for p in weakened_tests(original, after)]
        return problems

    def _environment(self, tmp: Path) -> dict[str, str]:
        """Configuração própria, sem a configuração global da máquina, e um banco
        de sessões por execução. Só a chave do OpenRouter passa adiante. O PWD
        aponta para a cópia de trabalho: o OpenCode cria a sessão no PWD herdado,
        e não na pasta em que o processo roda."""
        config = tmp / "opencode.json"
        settings = opencode_config(
            self.model, self.temperature, self.provider, self.reasoning_effort
        )
        config.write_text(json.dumps(settings, indent=2), encoding="utf-8")
        key = os.getenv("OPENROUTER_API_KEY") or os.getenv("LLM_API_KEY") or ""
        env = {k: v for k, v in os.environ.items() if not k.startswith(SECRET_PREFIXES)}
        env.update(
            OPENCODE_CONFIG=str(config),
            OPENCODE_DISABLE_AUTOUPDATE="1",
            OPENCODE_DB=str(tmp / "opencode.db"),
            XDG_CONFIG_HOME=str(tmp / "config"),
            OPENROUTER_API_KEY=key,
            OPENCODE_EXPERIMENTAL_OUTPUT_TOKEN_MAX=str(self.max_tokens),
            PWD=str(self.workspace.path),
        )
        return env

    def _export(self, env: dict[str, str]) -> None:
        """Guarda a sessão em session_run-<n>.json."""
        path = self._path("session_run-{n}.json")
        try:
            listing = subprocess.run(
                [*self.command, "session", "list", "--format", "json", "-n", "1"],
                cwd=self.workspace.path,
                env=env,
                capture_output=True,
                text=True,
                encoding="utf-8",
                timeout=120,
            )
            session = json.loads(listing.stdout)[0]["id"]
            with path.open("wb") as f:
                exported = subprocess.run(
                    [*self.command, "export", session],
                    cwd=self.workspace.path,
                    env=env,
                    stdout=f,
                    stderr=subprocess.PIPE,
                    timeout=120,
                )
            if exported.returncode:
                detail = exported.stderr.decode("utf-8", errors="replace").strip()
                raise RuntimeError(f"código {exported.returncode}: {detail[-500:]}")
            self.summary.tokens = session_tokens(
                json.loads(path.read_text(encoding="utf-8"))
            )
        except Exception as e:
            path.write_text(
                json.dumps({"erro": f"{type(e).__name__}: {e}"}), encoding="utf-8"
            )

    def _path(self, pattern: str) -> Path:
        self.directory.mkdir(parents=True, exist_ok=True)
        return self.directory / pattern.format(n=self.n)

    def _write_summary(self) -> None:
        self._path("summary_run-{n}.json").write_text(
            self.summary.model_dump_json(indent=2), encoding="utf-8"
        )


def _run(
    cmd: list[str], cwd: Path, env: dict[str, str], timeout: int
) -> tuple[int, bool, str]:
    posix = sys.platform != "win32"
    with subprocess.Popen(
        cmd,
        cwd=cwd,
        env=env,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        start_new_session=posix,
    ) as proc:
        try:
            output, _ = proc.communicate(timeout=timeout)
            timed_out = False
        except subprocess.TimeoutExpired:
            if posix:
                os.killpg(proc.pid, signal.SIGKILL)
            else:
                proc.kill()
            output, _ = proc.communicate()
            timed_out = True
    return proc.returncode, timed_out, output.decode("utf-8", errors="replace")


def _version(command: Sequence[str]) -> str:
    proc = subprocess.run(
        [*command, "--version"], capture_output=True, text=True, timeout=120
    )
    if proc.returncode:
        detail = proc.stderr.strip()
        raise RuntimeError(f"OpenCode não encontrado ou com erro: {detail}")
    return proc.stdout.strip()


def _committed(file: str) -> bool:
    parts = Path(file).parts
    return not NOT_COMMITTED.intersection(parts) and not file.endswith(".pyc")


def _git_show(repo: Path, file: str) -> str | None:
    command = ["git", "show", f"HEAD:{file}"]
    proc = subprocess.run(command, cwd=repo, capture_output=True)
    if proc.returncode:
        return None
    return proc.stdout.decode("utf-8", errors="replace")


def _scope(o: Occurrence) -> str:
    if o.function_name != MODULE_SCOPE:
        return qualified_name(o)
    return f"class {o.class_name}" if o.class_name else "module level"


def _describe(summary: OpenCodeSummary) -> str:
    counts = ", ".join(f"{n} {status}" for status, n in summary.outcomes.items())
    text = f"{summary.run_id}: {summary.status}"
    if counts:
        text += f" ({counts})"
    if summary.timed_out:
        text += " [tempo esgotado]"
    if summary.error:
        text += f" - {summary.error}"
    return text
