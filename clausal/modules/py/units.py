"""Backward compatibility — canonical implementation in clausal.modules.units."""
from clausal.modules.units import *  # noqa: F401,F403
from clausal.modules import units as _units


def __getattr__(name: str):
    # A star import copies only the names bound in the canonical module; a
    # retired unit spelling (``Metre``) is refused there, naming the current
    # one (removed in 2.0, operator ruling 2026-11-28).
    return _units._refuse_retired_name(name, __name__)
