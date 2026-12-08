"""Privacy-safe target fingerprint for Lite cache (Phase 9 lite support)."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from .version import PROBE_PLAN_VERSION, __version__


@dataclass(frozen=True)
class Fingerprint:
    key: str
    components: dict[str, Any]

    def short(self) -> str:
        return self.key[:12]


def _h(value: Any) -> str:
    raw = json.dumps(value, sort_keys=True, default=str).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _core_version() -> str | None:
    try:
        from importlib.metadata import version

        return version("model-serving-minefield")
    except Exception:
        return None


def _host_hash(parts: Any) -> str | None:
    """SHA-256 of host:port, so two servers never share a cache entry.

    Only the digest enters the components; the hostname itself is never stored or printed.
    """
    try:
        host = (parts.hostname or "").lower()
        port = parts.port
    except ValueError:
        return None
    if not host:
        return None
    return hashlib.sha256(f"{host}:{port or ''}".encode()).hexdigest()


def build_fingerprint(
    *,
    model: str | None = None,
    base_url: str | None = None,
    runtime: str | None = None,
    runtime_version: str | None = None,
    quant: str | None = None,
    chat_template_hash: str | None = None,
    reasoning_mode: str | None = None,
    tool_mode: str | None = None,
    generation_settings: Mapping[str, Any] | None = None,
    extra: Mapping[str, Any] | None = None,
) -> Fingerprint:
    # Strip hostnames from base_url for privacy — keep only scheme+path shape hint
    url_shape = None
    host_hash = None
    if base_url:
        try:
            from urllib.parse import urlsplit

            parts = urlsplit(base_url)
            url_shape = f"{parts.scheme}://[host]{parts.path}"
            host_hash = _host_hash(parts)
        except Exception:
            url_shape = "[url]"

    components = {
        "model": model,
        "url_shape": url_shape,
        "host_sha256": host_hash,
        "runtime": runtime,
        "runtime_version": runtime_version,
        "quant": quant,
        "chat_template_hash": chat_template_hash,
        "reasoning_mode": reasoning_mode,
        "tool_mode": tool_mode,
        "generation_settings": dict(generation_settings or {}),
        "minefield_plugin": __version__,
        "minefield_core": _core_version(),
        "probe_plan_version": PROBE_PLAN_VERSION,
    }
    if extra:
        # Only allow explicitly passed non-PII keys
        for k, v in extra.items():
            if k.lower() in {"hostname", "username", "api_key", "token"}:
                continue
            components[k] = v
    key = _h(components)
    return Fingerprint(key=key, components=components)


def fingerprint_for_hermes_target(
    *,
    model: str | None,
    base_url: str,
    reasoning_mode: str = "from_config",
) -> Fingerprint:
    """Shared Lite-cache fingerprint for status + check.

    Must stay identical across commands so status can see cached Lite results.
    Uses config-resolved model/base_url only (no live detect) — cheap and stable.
    """
    return build_fingerprint(
        model=model,
        base_url=base_url,
        reasoning_mode=reasoning_mode,
    )
