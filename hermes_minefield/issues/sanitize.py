"""Sanitize issue/candidate packets before any preview or upload."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from ..privacy import redact_text, sanitize_mapping, url_shape

FORBIDDEN_KEYS = {
    "authorization",
    "api_key",
    "token",
    "password",
    "cookie",
    "private_key",
    "ssh",
    "prompt",
    "messages",
    "conversation",
    "tool_output",
}


def sanitize_issue_body(text: str) -> str:
    return redact_text(text, keep_ips=False)


def sanitize_packet(packet: Mapping[str, Any]) -> dict[str, Any]:
    # The endpoint URL is reduced to its shape before anything else: credentials,
    # internal host names (box.local, gpu.corp.example) and addresses never leave.
    pre: dict[str, Any] = dict(packet)
    env = pre.get("environment")
    if isinstance(env, Mapping):
        env2 = dict(env)
        url = env2.get("base_url")
        if isinstance(url, str):
            env2["base_url"] = url_shape(url)
        pre["environment"] = env2
    return sanitize_mapping(pre, drop_keys=FORBIDDEN_KEYS)
