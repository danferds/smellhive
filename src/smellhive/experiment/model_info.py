"""model subcommand: a snapshot of the metadata of the model and its providers on
OpenRouter."""

import json
import urllib.request
from collections.abc import Callable

from smellhive.contracts import utc_now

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
        raise ValueError(f"{model} is not in the OpenRouter catalog.")
    endpoints = get(f"/models/{model}/endpoints")["data"]["endpoints"]
    return {
        "fetched_at": utc_now(),
        "pinned_provider": provider,
        "model": {k: found[0].get(k) for k in MODEL_FIELDS},
        "providers": [{k: e.get(k) for k in PROVIDER_FIELDS} for e in endpoints],
    }


def check_providers(snapshot: dict) -> tuple[bool, str]:
    """Tell whether the experiment can run with the providers of the snapshot. The
    pinned provider must point to a single variant."""
    pinned = snapshot["pinned_provider"]
    providers = snapshot["providers"]
    names = ", ".join(p["provider_name"] for p in providers) or "none"
    if not providers:
        return False, "No provider serves the model."
    variants = pinned_variants(pinned, providers) if pinned else []
    if pinned and not variants:
        missing = f"The pinned provider ({pinned}) does not serve the model."
        return False, f"{missing} Providers: {names}."
    if len(variants) > 1:
        return False, (
            f"The pinned provider ({pinned}) has {len(variants)} variants for the "
            f"model: {', '.join(variants)}. Pin one of them in LLM_PROVIDER."
        )
    if pinned:
        return True, f"Providers: {names}. The calls only go to {variants[0]}."
    if len(providers) > 1:
        return True, (
            f"Providers: {names}. Without LLM_PROVIDER, OpenRouter may send the "
            "calls to any of them."
        )
    return True, f"Providers: {names}."


def pinned_variants(pinned: str, providers: list[dict]) -> list[str]:
    """The provider tags that LLM_PROVIDER reaches: the tag itself, if it exists, or
    all the variants of the provider with that name."""
    tags = [(p.get("tag") or "").lower() for p in providers]
    pinned = pinned.lower()
    if pinned in tags:
        return [pinned]
    return [tag for tag in tags if tag.split("/")[0] == pinned]
