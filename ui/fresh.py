"""Keeps the imported modules in step with the files on disk.

When a new version is deployed, the hosting service re-runs app.py from the new file but
can keep the OLDER copies of the imported modules in memory. app.py then calls functions
with arguments the old copies do not know, and the page stops with an error until the app
is rebooted by hand. `refresh` prevents that: it reloads a module whenever its file is
newer than the copy in memory.
"""

from __future__ import annotations

import importlib
import os
from types import ModuleType

_LOADED: dict[str, float] = {}      # module name -> modification time of the file it was loaded from


def refresh(*modules: ModuleType, trust_first: tuple[ModuleType, ...] = ()) -> None:
    """Reload every module whose file changed since it was loaded.

    The first time a module is seen, nothing is known about the copy in memory, so it is
    reloaded once to be safe - except the modules in `trust_first`, which are taken as
    they are (used for modules that tests replace parts of).
    """
    for module in modules:
        changed = os.path.getmtime(module.__file__)
        seen = _LOADED.get(module.__name__)
        if seen is None and any(module is m for m in trust_first):
            pass
        elif seen != changed:
            importlib.reload(module)
        _LOADED[module.__name__] = changed
