"""Subcomando modelo: a foto dos metadados do modelo e dos provedores no OpenRouter."""

import json
import urllib.request
from collections.abc import Callable

from py_smell_agents.contracts import utc_now

API = "https://openrouter.ai/api/v1"
MODEL_FIELDS = (
    "id",
    "canonical_slug",
    "hugging_face_id",
    "name",
    "created",
    "context_length",
    "pricing",
)
PROVIDER_FIELDS = (
    "provider_name",
    "tag",
    "quantization",
    "context_length",
    "max_completion_tokens",
    "pricing",
)


def fetch(path: str) -> dict:
    with urllib.request.urlopen(f"{API}{path}", timeout=60) as response:
        return json.load(response)


def model_snapshot(
    model: str, provider: str | None, get: Callable[[str], dict] = fetch
) -> dict:
    found = [m for m in get("/models")["data"] if m["id"] == model]
    if not found:
        raise ValueError(f"{model} não está no catálogo do OpenRouter.")
    endpoints = get(f"/models/{model}/endpoints")["data"]["endpoints"]
    return {
        "consultado_em": utc_now(),
        "provedor_fixado": provider,
        "modelo": {k: found[0].get(k) for k in MODEL_FIELDS},
        "provedores": [{k: e.get(k) for k in PROVIDER_FIELDS} for e in endpoints],
    }


def check_providers(snapshot: dict) -> tuple[bool, str]:
    """Diz se o experimento pode rodar com os provedores da foto."""
    pinned = snapshot["provedor_fixado"]
    providers = snapshot["provedores"]
    names = ", ".join(p["provider_name"] for p in providers) or "nenhum"
    slugs = {(p.get("tag") or "").split("/")[0].lower() for p in providers}
    if not providers:
        return False, "Nenhum provedor serve o modelo."
    if pinned and pinned.lower() not in slugs:
        missing = f"O provedor fixado ({pinned}) não serve o modelo."
        return False, f"{missing} Provedores: {names}."
    if pinned:
        return True, f"Provedores: {names}. As chamadas vão só para {pinned}."
    if len(providers) > 1:
        return True, (
            f"Provedores: {names}. Sem LLM_PROVIDER, o OpenRouter pode mandar as "
            "chamadas a qualquer um deles."
        )
    return True, f"Provedores: {names}."
