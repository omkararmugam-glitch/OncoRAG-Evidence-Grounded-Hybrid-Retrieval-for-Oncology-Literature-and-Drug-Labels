"""Make `import src...` work when pytest is run from the project root."""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import os

# Tests must never serve or fill the on-disk model cache.
os.environ["LLM_CACHE"] = "0"
