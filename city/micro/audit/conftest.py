"""Import the same modules as the command line tools."""
import os
import sys
import tempfile
from pathlib import Path

MICRO = Path(__file__).resolve().parents[1]
for folder in ("checks", "learn", "network/working_v2", "network/junction_load", "observe/measure"):
    sys.path.insert(0, str(MICRO / folder))

# Keep compiled code out of the reviewed folders.
_cache = tempfile.TemporaryDirectory()
os.environ["NUMBA_CACHE_DIR"] = _cache.name
