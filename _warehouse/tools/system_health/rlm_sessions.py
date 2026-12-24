"""Compatibility API for the retired parallel RLM session store.

Persistence is now implemented by the canonical Beads-backed session store.
"""
from .beads_session_store import append_message, close_session, create_session, inspect_sessions, resume_session

__all__ = ["append_message", "close_session", "create_session", "inspect_sessions", "resume_session"]
