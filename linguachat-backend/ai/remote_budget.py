"""Fail closed before constructing any paid client. No implicit local grants."""
from contextlib import contextmanager
from contextvars import ContextVar
import json
import os
import re

from ai.provider_policy import real_provider_allowed

MAX_INPUT_BYTES = 16_384
OUTPUT_LIMITS = {"chat": 300, "evaluate": 200}
_scope = ContextVar("remote_scope", default=(None, None))


class RemoteUnavailable(RuntimeError):
    pass


@contextmanager
def remote_scope(subject, reserve):
    """Only server dependencies supply a verified account and an atomic lease factory."""
    token = _scope.set((subject, reserve))
    try:
        yield
    finally:
        _scope.reset(token)


def structured_response(*, kind, model, messages, schema, timeout):
    subject, reserve = _scope.get()
    if not subject or not callable(reserve) or not real_provider_allowed():
        raise RemoteUnavailable()
    if not re.fullmatch(r"[a-zA-Z0-9._-]{1,64}", model):
        raise RemoteUnavailable()
    wire = json.dumps(messages, ensure_ascii=False, allow_nan=False)
    # Include the server schema in the serialized input budget before admission.
    # This is a byte ceiling, separate from output tokens and the full price bound.
    definition = json.dumps(schema.model_json_schema(), ensure_ascii=False, allow_nan=False)
    size = len(wire.encode("utf-8")) + len(definition.encode("utf-8"))
    if size > MAX_INPUT_BYTES or re.search(
        r"(?i)\b(?:bearer\s+\S+|sk-[\w-]{8,}|sb_secret_[\w-]+|gh[pousr]_[\w-]{12,}|github_pat_[\w-]+|"
        r"(?:password|access_token|refresh_token|api_key)\s*[:=]|eyJ[\w-]+\.eyJ[\w-]+\.[\w-]+|[\w.+-]+@[\w.-]+\.[a-z]{2,})", wire
    ):
        raise RemoteUnavailable()
    # The shared adapter must atomically enforce per-account rate, concurrency,
    # model allowance and global spend. Reserve conservatively, never on credit.
    cap = OUTPUT_LIMITS[kind]
    with reserve(subject, kind, model, size, cap) as granted:
        if granted is not True:
            raise RemoteUnavailable()
        from openai import OpenAI

        with OpenAI(api_key=os.environ["OPENAI_API_KEY"], base_url="https://api.openai.com/v1", max_retries=0,
                    timeout=min(20.0, max(1.0, timeout))) as client:
            result = client.responses.parse(model=model, input=messages, text_format=schema,
                                            max_output_tokens=cap, store=False)
            parsed = result.output_parsed
            if not isinstance(parsed, schema):
                raise RemoteUnavailable()
            return parsed
