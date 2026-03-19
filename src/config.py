"""
Legacy config compatibility layer for imports under src/.
"""

from config_loader import create_legacy_config_module

_legacy = create_legacy_config_module()

for _k, _v in _legacy.items():
    globals()[_k] = _v

