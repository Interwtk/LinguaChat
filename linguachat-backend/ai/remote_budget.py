"""Fail closed before constructing any paid client. No implicit local grants."""
from contextlib import contextmanager
from contextvars import ContextVar
from functools import lru_cache
import json
import logging
import os
import re
import time

from ai.provider_policy import real_provider_allowed
from ai.tutor_cost import estimate_usd
from ai.tutor_models import CANDIDATES, REFERENCE, shadow_model

MAX_INPUT_BYTES = 16_384
OUTPUT_LIMITS = {"chat": 300, "evaluate": 200}
# Network timeouts per phase, below the browser's 8 s and 6 s request timers.
TRANSPORT_SECONDS = {"chat": 6.0, "evaluate": 4.0}
_scope = ContextVar("remote_scope", default=(None, None))
logger = logging.getLogger(__name__)
_PRIVATE = re.compile(
    r"\b(?:bearer\s+\S+|sk-[\w-]{8,}|sb_secret_[\w-]+|gh[pousr]_[\w-]{12,}|github_pat_[\w-]+|"
    r"(?:password|access_token|refresh_token|api_key)\s*[:=]|eyJ[\w-]+\.eyJ[\w-]+\.[\w-]+|"
    r"[\w.+-]+@[\w.-]+\.[a-z]{2,}|\d{7,}\b)", re.I,
)


class RemoteUnavailable(RuntimeError):
    pass


def check_private(text: str) -> None:
    if _PRIVATE.search(text):
        raise RemoteUnavailable()


@contextmanager
def remote_scope(subject, reserve):
    """Only server dependencies supply a verified account and an atomic lease factory."""
    token = _scope.set((subject, reserve))
    try:
        yield
    finally:
        _scope.reset(token)


@lru_cache(maxsize=4)
def _schema_bytes(schema):
    # Only fixed, server-defined classes are cached. Include SDK strict expansion.
    from openai.lib._pydantic import to_strict_json_schema
    definitions = (schema.model_json_schema(), to_strict_json_schema(schema))
    return max(len(json.dumps(d, ensure_ascii=False, allow_nan=False).encode()) for d in definitions)


def _measure(kind, model, route, start, result, status):
    """One consumption event per attempted transport, even if the tutor uses local feedback."""
    usage = getattr(result, "usage", None)
    details = getattr(usage, "input_tokens_details", None)

    def count(obj, name):
        value = getattr(obj, name, None)
        return value if type(value) is int and value >= 0 else None

    inputs, outputs = count(usage, "input_tokens"), count(usage, "output_tokens")
    read, written = count(details, "cached_tokens"), count(details, "cache_write_tokens")
    cost = None
    if inputs and outputs is not None:
        cost = estimate_usd(model, inputs, outputs, read=read, written=written,
                            tier=getattr(result, "service_tier", None))
    logger.info("tutor_transport %s", json.dumps({
        "model": model, "kind": kind, "status": status, "shadow": shadow_model(route),
        "elapsed_ms": round((time.monotonic() - start) * 1000),
        "reasoning_tokens": count(getattr(usage, "output_tokens_details", None), "reasoning_tokens"),
        "input_tokens": inputs, "output_tokens": outputs, "cached_tokens": read,
        "cache_write_tokens": written, "estimated_usd": str(cost) if cost is not None else None,
    }))


def structured_response(*, kind, model, messages, schema, timeout, route="advanced"):
    subject, reserve = _scope.get()
    if not subject or not callable(reserve) or not real_provider_allowed():
        raise RemoteUnavailable()
    # Candidate selection is shadow-only. No ambient model change can promote a trial.
    if model != REFERENCE or kind not in OUTPUT_LIMITS or route not in CANDIDATES:
        raise RemoteUnavailable()
    wire = json.dumps(messages, ensure_ascii=False, allow_nan=False)
    check_private(wire)
    size = len(wire.encode()) + _schema_bytes(schema)
    if size > MAX_INPUT_BYTES:
        raise RemoteUnavailable()
    cap = OUTPUT_LIMITS[kind]
    with reserve(subject, kind, model, size, cap) as granted:
        if granted is not True:
            raise RemoteUnavailable()
        from openai import OpenAI

        start, result, status = time.monotonic(), None, "error"
        try:
            with OpenAI(api_key=os.environ["OPENAI_API_KEY"], base_url="https://api.openai.com/v1",
                        max_retries=0, timeout=min(TRANSPORT_SECONDS[kind], max(1.0, timeout))) as client:
                result = client.responses.parse(model=model, input=messages, text_format=schema,
                                                service_tier="default", max_output_tokens=cap, store=False)
                status = "incomplete"
                if result.status != "completed" or not isinstance(result.output_parsed, schema):
                    raise RemoteUnavailable()
                status = "completed"
                return result.output_parsed
        finally:
            _measure(kind, model, route, start, result, status)
