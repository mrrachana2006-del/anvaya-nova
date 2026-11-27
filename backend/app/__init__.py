"""
ANVAYA NOVA - Bio-Quality AI Core Backend
"""
import sys
from pathlib import Path

__version__ = "0.1.0"

# Automatically ensure project root is on sys.path
_project_root = str(Path(__file__).resolve().parent.parent.parent)
if _project_root not in sys.path:
    sys.path.insert(0, _project_root)

# Compatibility patch for Starlette 1.10+ and FastAPI 0.115 on Python 3.13
import starlette.routing
import fastapi

_orig_router_init = starlette.routing.Router.__init__

def _compat_router_init(self, *args, **kwargs):
    on_startup = kwargs.pop("on_startup", None)
    on_shutdown = kwargs.pop("on_shutdown", None)
    self.on_startup = [] if on_startup is None else list(on_startup)
    self.on_shutdown = [] if on_shutdown is None else list(on_shutdown)
    return _orig_router_init(self, *args, **kwargs)

starlette.routing.Router.__init__ = _compat_router_init
fastapi.FastAPI.max_body_size = None
