"""Shared HTTP helper for the providers: one POST, errors turned into LlmError."""

import httpx

from assistant_app.backend.llm.base import LlmError

BUSY_STATUSES = {500, 502, 503, 504}


def post_json(
    provider: str,
    url: str,
    headers: dict[str, str],
    body: dict,
    timeout: float,
    transport: httpx.BaseTransport | None = None,
) -> dict:
    try:
        with httpx.Client(timeout=timeout, transport=transport) as client:
            response = client.post(url, headers=headers, json=body)
    except httpx.TimeoutException as exc:
        raise LlmError("timeout", f"{provider} did not answer in {timeout:g} s.", provider) from exc
    except httpx.TransportError as exc:
        raise LlmError("unavailable", f"Cannot reach {provider}: {exc}", provider) from exc

    if response.status_code == 429:
        raise LlmError("rate_limit", f"{provider} rate limit reached (429).", provider)
    if response.status_code in BUSY_STATUSES:
        raise LlmError("unavailable", f"{provider} is busy ({response.status_code}).", provider)
    if response.status_code >= 400:
        raise LlmError(
            "error", f"{provider} error {response.status_code}: {response.text[:300]}", provider
        )
    try:
        return response.json()
    except ValueError as exc:
        raise LlmError("error", f"{provider} sent a reply that is not JSON.", provider) from exc
