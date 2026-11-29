"""
Structured logging setup.
"""

import logging
import json
import sys


class StructuredFormatter(logging.Formatter):
    """Outputs log messages as structured JSON lines."""

    def format(self, record):
        log_data = {
            "time": self.formatTime(record),
            "level": record.levelname,
            "message": record.getMessage(),
        }
        # Add any extra fields (subject_id, file_id, step, etc.)
        for key in ("subject_id", "file_id", "step", "duration_ms", "gate", "passed"):
            if hasattr(record, key):
                log_data[key] = getattr(record, key)
        return json.dumps(log_data)


def setup_logging():
    """Configure the root logger with structured output."""
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(StructuredFormatter())

    root = logging.getLogger()
    root.setLevel(logging.INFO)
    root.addHandler(handler)

    # Quiet down noisy libraries
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)
    logging.getLogger("httpx").setLevel(logging.WARNING)


logger = logging.getLogger("gapfinder")
