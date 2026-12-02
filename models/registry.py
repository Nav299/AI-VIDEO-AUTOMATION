"""Loads and filters the evaluated open-source model & repository catalog."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List


CATALOG_PATH = Path(__file__).resolve().parent / "catalog.json"


def load_model_catalog() -> List[Dict[str, Any]]:
    """Return all evaluated AI model and tool entries."""
    return json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
