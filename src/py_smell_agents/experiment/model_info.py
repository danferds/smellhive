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
    """Diz se o experimento pode rodar com os provedores da foto. O provedor
    fixado precisa apontar para uma variante só."""
    pinned = snapshot["provedor_fixado"]
    providers = snapshot["provedores"]
    names = ", ".join(p["provider_name"] for p in providers) or "nenhum"
    if not providers:
        return False, "Nenhum provedor serve o modelo."
    variants = pinned_variants(pinned, providers) if pinned else []
    if pinned and not variants:
        missing = f"O provedor fixado ({pinned}) não serve o modelo."
        return False, f"{missing} Provedores: {names}."
    if len(variants) > 1:
        return False, (
            f"O provedor fixado ({pinned}) tem {len(variants)} variantes para o "
            f"modelo: {', '.join(variants)}. Fixe uma delas no LLM_PROVIDER."
        )
    if pinned:
        return True, f"Provedores: {names}. As chamadas vão só para {variants[0]}."
    if len(providers) > 1:
        return True, (
            f"Provedores: {names}. Sem LLM_PROVIDER, o OpenRouter pode mandar as "
            "chamadas a qualquer um deles."
        )
    return True, f"Provedores: {names}."


def pinned_variants(pinned: str, providers: list[dict]) -> list[str]:
    """As etiquetas dos provedores que o LLM_PROVIDER alcança: a própria
    etiqueta, se ela existe, ou todas as variantes do provedor com esse nome."""
    tags = [(p.get("tag") or "").lower() for p in providers]
    pinned = pinned.lower()
    if pinned in tags:
        return [pinned]
    return [tag for tag in tags if tag.split("/")[0] == pinned]
