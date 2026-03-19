"""
Legacy config compatibility layer.

This module exposes the historical global variables (e.g. TD_API_URL) by
reading the new unified config.yaml via ConfigLoader.
"""

from src.config_loader import create_legacy_config_module

_legacy = create_legacy_config_module()

# Export legacy keys as module-level globals.
for _k, _v in _legacy.items():
    globals()[_k] = _v

