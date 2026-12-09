"""Resolve OpenAI-compatible LLM routing for MiroFish, SEC summaries, and chat.

xAI Grok is OpenAI-compatible at ``https://api.x.ai/v1``. Prefer ``XAI_API_KEY``
(or ``MIROFISH_API_KEY``) when the model is Grok — never send an OpenAI key to
xAI. Process env overrides file env, matching ``config.py``.

Daytime scan and tab agents use ``resolve_daytime_llm_endpoint``. That helper
does not read ``LLM_MODEL_NAME`` or ``LLM_BASE_URL``.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any, Mapping

XAI_DEFAULT_BASE_URL = "https://api.x.ai/v1"
DEFAULT_OPENAI_MODEL = "gpt-4o-mini"
DEFAULT_GROK_MODEL = "grok-4.6"
DAYTIME_LLM_MODEL_ENV = "DAYTIME_LLM_MODEL"
DAYTIME_LLM_BASE_URL_ENV = "DAYTIME_LLM_BASE_URL"


@dataclass(frozen=True)
class LlmEndpoint:
    api_key: str
    base_url: str
    model: str
    provider: str  # xai | openai | custom | none

    def public_dict(self) -> dict[str, str]:
        return {
            "llm_provider": self.provider,
            "llm_model": self.model,
            "llm_base_url": self.base_url,
        }


def _first(*vals: str) -> str:
    for val in vals:
        text = str(val or "").strip()
        if text:
            return text
    return ""


def _lookup(key: str, file_env: Mapping[str, str]) -> str:
    raw = os.environ.get(key)
    if raw is not None and str(raw).strip() != "":
        return str(raw).strip()
    return str(file_env.get(key, "") or "").strip()


def resolve_llm_endpoint(
    file_env: Mapping[str, str] | None = None,
    *,
    overrides: Mapping[str, str] | None = None,
) -> LlmEndpoint:
    """Pick provider, model, base URL, and key from file env + process env.

    ``overrides`` are in-memory values. A key that is present there wins over
    process env and ``file_env``, including when the value is empty. The tab
    agent lab uses this so ``LLM_MODEL_NAME`` and ``LLM_BASE_URL`` stay off
    the ``.env`` file. Daytime scan passes its own overrides from
    ``resolve_daytime_llm_endpoint`` and does not read those two variables.
    """
    env = file_env or {}
    forced = overrides or {}

    def pick(key: str) -> str:
        if key in forced:
            return str(forced.get(key) or "").strip()
        return _lookup(key, env)

    model = pick("LLM_MODEL_NAME")
    base_url = pick("LLM_BASE_URL")
    xai_key = pick("XAI_API_KEY")
    miro_key = pick("MIROFISH_API_KEY")
    openai_key = _first(pick("OPENAI_API_KEY"), pick("OPENAI_KEY"))

    grok_model = bool(model) and model.lower().startswith("grok")
    xai_host = "x.ai" in base_url.lower()
    if not model and (xai_key or xai_host):
        model = DEFAULT_GROK_MODEL
        grok_model = True

    if grok_model or xai_host:
        if not base_url:
            base_url = XAI_DEFAULT_BASE_URL
        if not model:
            model = DEFAULT_GROK_MODEL
        api_key = _first(xai_key, miro_key)
        provider = "xai"
    else:
        if not model:
            model = DEFAULT_OPENAI_MODEL
        api_key = _first(miro_key, openai_key, xai_key)
        provider = "custom" if base_url else "openai"

    if not api_key:
        provider = "none"
    return LlmEndpoint(api_key=api_key, base_url=base_url, model=model, provider=provider)


def resolve_daytime_llm_endpoint(
    file_env: Mapping[str, str] | None = None,
) -> LlmEndpoint:
    """Endpoint for the daytime scan and tab agents.

    Does not read ``LLM_MODEL_NAME`` or ``LLM_BASE_URL``. Those still route
    strategy chat, SEC summaries, the debate committee, and the overnight lab.
    ``DAYTIME_LLM_MODEL`` defaults to Grok. ``DAYTIME_LLM_BASE_URL`` defaults
    to ``https://api.x.ai/v1`` when the model id starts with ``grok``.
    """
    env = file_env or {}
    model = _lookup(DAYTIME_LLM_MODEL_ENV, env)
    base_url = _lookup(DAYTIME_LLM_BASE_URL_ENV, env)
    if not model:
        model = DEFAULT_GROK_MODEL
    if not base_url and model.lower().startswith("grok"):
        base_url = XAI_DEFAULT_BASE_URL
    return resolve_llm_endpoint(
        env,
        overrides={
            "LLM_MODEL_NAME": model,
            "LLM_BASE_URL": base_url,
        },
    )


def endpoint_from_result(result: Mapping[str, Any] | None) -> dict[str, str]:
    """Public llm_* fields from a simulation payload (never includes the key)."""
    if not isinstance(result, dict):
        return {"llm_provider": "", "llm_model": "", "llm_base_url": ""}
    return {
        "llm_provider": str(result.get("llm_provider") or ""),
        "llm_model": str(result.get("llm_model") or ""),
        "llm_base_url": str(result.get("llm_base_url") or ""),
    }
