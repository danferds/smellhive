import pytest

from smellhive.experiment.model_info import check_providers, model_snapshot

MODEL = "mistralai/devstral-2512"
PRICING = {"prompt": "0.0000004", "completion": "0.000002"}


def endpoint(name, tag):
    return {
        "provider_name": name,
        "tag": tag,
        "quantization": "unknown",
        "context_length": 262144,
        "max_completion_tokens": 209715,
        "pricing": PRICING,
        "uptime_last_30m": 100,
    }


def catalog(*endpoints):
    model = {
        "id": MODEL,
        "canonical_slug": MODEL,
        "hugging_face_id": "mistralai/Devstral-2-123B-Instruct-2512",
        "name": "Mistral: Devstral 2 2512",
        "created": 1765285419,
        "context_length": 262144,
        "pricing": PRICING,
        "description": "long",
    }
    answers = {
        "/models": {"data": [{"id": "other/model"}, model]},
        f"/models/{MODEL}/endpoints": {"data": {"endpoints": list(endpoints)}},
    }
    return answers.__getitem__


def test_snapshot_keeps_the_pilot_fields_and_the_pinned_provider():
    snapshot = model_snapshot(
        MODEL, "mistral", catalog(endpoint("Mistral", "mistral/eu"))
    )
    assert snapshot["pinned_provider"] == "mistral"
    assert snapshot["model"]["hugging_face_id"].startswith("mistralai/Devstral-2")
    assert "description" not in snapshot["model"]
    assert snapshot["providers"] == [
        {
            "provider_name": "Mistral",
            "tag": "mistral/eu",
            "quantization": "unknown",
            "context_length": 262144,
            "max_completion_tokens": 209715,
            "pricing": PRICING,
        }
    ]
    with pytest.raises(ValueError):
        model_snapshot("not/found", None, catalog())


DEEPINFRA = [
    ("DeepInfra", "deepinfra/fp8"),
    ("DeepInfra", "deepinfra/fp8/flex"),
    ("DeepInfra", "deepinfra/fp8/priority"),
]


@pytest.mark.parametrize(
    ("pinned", "endpoints", "ok", "text"),
    [
        ("mistral", [("Mistral", "mistral/eu")], True, "only go to mistral"),
        ("mistral", [("Mistral", "mistral/eu"), ("Other", "other/fp8")], True, "only"),
        ("mistral", [("Other", "other/fp8")], False, "does not serve the model"),
        ("deepinfra/fp8", DEEPINFRA, True, "only go to deepinfra/fp8."),
        ("deepinfra", DEEPINFRA, False, "3 variants for the model: deepinfra/fp8,"),
        ("deepinfra/fp4", DEEPINFRA, False, "does not serve the model"),
        (
            None,
            [("Mistral", "mistral/eu"), ("Other", "other")],
            True,
            "Without LLM_PROVIDER",
        ),
        (None, [], False, "No provider"),
    ],
)
def test_providers_are_checked_against_the_pinned_one(pinned, endpoints, ok, text):
    snapshot = model_snapshot(
        MODEL, pinned, catalog(*(endpoint(*e) for e in endpoints))
    )
    result, message = check_providers(snapshot)
    assert result is ok
    assert text in message
