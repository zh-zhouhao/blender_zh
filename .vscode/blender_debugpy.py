"""Start the Python debugger listener inside Blender's embedded interpreter."""

import importlib.util
import os
from pathlib import Path
import sys


def start_debugger():
    if importlib.util.find_spec("debugpy") is None:
        extensions_dir = Path.home() / ".vscode" / "extensions"
        libraries = (
            path
            for path in extensions_dir.glob("ms-python.debugpy-*/bundled/libs")
            if (path / "debugpy" / "__init__.py").is_file()
        )
        # An extension update can leave more than one version on disk.
        latest = max(libraries, key=lambda path: path.parents[1].stat().st_mtime, default=None)
        if latest is None:
            raise RuntimeError("Install the VS Code Python Debugger extension (ms-python.debugpy).")
        sys.path.insert(0, str(latest))

    import debugpy

    port = int(os.environ.get("BLENDER_DEBUGPY_PORT", "15678"))
    host, port = debugpy.listen(("127.0.0.1", port))
    print(f"Blender Python debugger listening on {host}:{port}", flush=True)


if __name__ == "__main__":
    start_debugger()
