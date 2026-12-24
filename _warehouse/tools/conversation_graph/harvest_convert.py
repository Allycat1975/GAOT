#!/usr/bin/env python3
"""Compatibility entry point for the canonical Hermes/RLM harvest converter.

Older process documents refer to this filename. Keeping the alias prevents an accidental
fallback to the retired direct-Anthropic implementation; all conversion now passes through the
export-approval gate, sanitisation, Beads session, and bounded RLM variable contract.
"""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from harvest_convert_ollama import main  # noqa: E402


if __name__ == "__main__":
    main()
