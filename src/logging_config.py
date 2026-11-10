"""
Logging setup: console + rotating file.

Two audiences, two handlers, deliberately different levels:

  * CONSOLE (stderr, default INFO) - the operator watching the demo. Terse,
    one line per pipeline stage. It goes to stderr rather than stdout so the
    pretty print()-based answer on stdout stays clean and separable:
    `python scripts/query.py > answer.txt` keeps the answer and the trace apart.

  * FILE (logs/clinicalrag.log, always DEBUG) - the post-mortem. Full detail
    with timestamps, module names and line numbers, rotating at 1 MB with five
    backups so a long experiment run cannot fill the disk.

Set LOG_LEVEL=WARNING for a quiet demo, or LOG_LEVEL=DEBUG to mirror everything
to the console.
"""

from __future__ import annotations

import logging
import logging.handlers
import os
import sys
from pathlib import Path

LOG_DIR_NAME = "logs"
LOG_FILE_NAME = "clinicalrag.log"
MAX_BYTES = 1_000_000
BACKUP_COUNT = 5

_CONFIGURED = False


def setup_logging(project_root: Path | None = None, force: bool = False) -> Path | None:
    """Configure the root logger. Idempotent - safe to call from every script.

    Returns the path of the log file, or None if the file handler could not be
    created (a read-only directory, for instance). Logging must never be the
    reason the pipeline fails, so file-handler problems degrade to
    console-only with a warning rather than raising.
    """
    global _CONFIGURED
    if _CONFIGURED and not force:
        return _current_log_path()

    root = logging.getLogger()
    root.setLevel(logging.DEBUG)  # handlers do the real filtering
    for handler in root.handlers[:]:
        root.removeHandler(handler)

    console_level = getattr(
        logging, os.getenv("LOG_LEVEL", "INFO").strip().upper(), logging.INFO
    )
    console = logging.StreamHandler(sys.stderr)
    console.setLevel(console_level)
    console.setFormatter(logging.Formatter("[%(levelname)s] %(name)s: %(message)s"))
    root.addHandler(console)

    log_path: Path | None = None
    try:
        root_dir = project_root or Path(__file__).resolve().parent.parent
        # LOG_DIR lets a SECOND process keep its own rotating file. On Windows
        # a RotatingFileHandler cannot roll a file another process holds open,
        # and it raises PermissionError at the moment it tries - which is what
        # ended a 24-question coverage sweep at question 24 while the
        # hallucination suite was writing the same file. Two processes against
        # one corpus is normal here (a measurement run and the dev API), so
        # the fix is a separate directory rather than care about ordering.
        override = os.getenv("LOG_DIR", "").strip()
        log_dir = Path(override) if override else root_dir / LOG_DIR_NAME
        log_dir.mkdir(parents=True, exist_ok=True)
        log_path = log_dir / LOG_FILE_NAME

        file_handler = logging.handlers.RotatingFileHandler(
            log_path, maxBytes=MAX_BYTES, backupCount=BACKUP_COUNT, encoding="utf-8"
        )
        file_handler.setLevel(logging.DEBUG)
        file_handler.setFormatter(
            logging.Formatter(
                "%(asctime)s %(levelname)-8s %(name)s:%(lineno)d - %(message)s"
            )
        )
        root.addHandler(file_handler)
    except OSError as exc:
        log_path = None
        root.warning("Could not open log file (%s); logging to console only.", exc)

    # These libraries log a lot at INFO and drown out our own messages.
    for noisy in ("httpx", "httpcore", "urllib3", "google_genai", "filelock", "openai"):
        logging.getLogger(noisy).setLevel(logging.WARNING)

    _CONFIGURED = True
    return log_path


def _current_log_path() -> Path | None:
    for handler in logging.getLogger().handlers:
        if isinstance(handler, logging.handlers.RotatingFileHandler):
            return Path(handler.baseFilename)
    return None


def get_logger(name: str) -> logging.Logger:
    """Module-level logger. Call setup_logging() once from the script entry point."""
    return logging.getLogger(name)
