"""Carga de configuración: config.yaml y, encima, config.local.yaml."""

from __future__ import annotations

from pathlib import Path

from . import paths


def merge(base: dict, extra: dict) -> dict:
    """Copia de base con extra encima (los diccionarios se juntan)."""
    return _merge(base, extra)


def _merge(base: dict, extra: dict) -> dict:
    out = dict(base)
    for key, value in extra.items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = _merge(out[key], value)
        else:
            out[key] = value
    return out


def load(config_path: str | None = None, local_path: str | None = None) -> dict:
    import yaml

    base_file = Path(config_path) if config_path else paths.app_dir() / "config.yaml"
    local_file = Path(local_path) if local_path else paths.app_dir() / "config.local.yaml"

    data: dict = {}
    if base_file.exists():
        data = yaml.safe_load(base_file.read_text(encoding="utf-8")) or {}
    if local_file.exists():
        local = yaml.safe_load(local_file.read_text(encoding="utf-8")) or {}
        data = _merge(data, local)
    return data


def get(cfg: dict, path: str, default=None):
    """cfg['a']['b'] con punto: get(cfg, 'api.party_id')."""
    node = cfg
    for part in path.split("."):
        if not isinstance(node, dict) or part not in node:
            return default
        node = node[part]
    return node
