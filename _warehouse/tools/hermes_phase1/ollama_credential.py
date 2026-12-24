"""Resolve the Ollama API key without storing it in the repository."""
from __future__ import annotations

import ctypes
import os
from ctypes import wintypes

CREDENTIAL_TARGET = "Genesis Holdings/Ollama API"
CRED_TYPE_GENERIC = 1


class _FILETIME(ctypes.Structure):
    _fields_ = [("dwLowDateTime", wintypes.DWORD), ("dwHighDateTime", wintypes.DWORD)]


class _CREDENTIALW(ctypes.Structure):
    _fields_ = [
        ("Flags", wintypes.DWORD),
        ("Type", wintypes.DWORD),
        ("TargetName", wintypes.LPWSTR),
        ("Comment", wintypes.LPWSTR),
        ("LastWritten", _FILETIME),
        ("CredentialBlobSize", wintypes.DWORD),
        ("CredentialBlob", ctypes.POINTER(ctypes.c_ubyte)),
        ("Persist", wintypes.DWORD),
        ("AttributeCount", wintypes.DWORD),
        ("Attributes", ctypes.c_void_p),
        ("TargetAlias", wintypes.LPWSTR),
        ("UserName", wintypes.LPWSTR),
    ]


def _load_from_windows_credential_manager() -> str | None:
    if os.name != "nt":
        return None
    advapi32 = ctypes.WinDLL("Advapi32.dll")
    cred_read = advapi32.CredReadW
    cred_read.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
                          ctypes.POINTER(ctypes.POINTER(_CREDENTIALW))]
    cred_read.restype = wintypes.BOOL
    cred_free = advapi32.CredFree
    cred_free.argtypes = [ctypes.c_void_p]

    credential_ptr = ctypes.POINTER(_CREDENTIALW)()
    if not cred_read(CREDENTIAL_TARGET, CRED_TYPE_GENERIC, 0, ctypes.byref(credential_ptr)):
        return None
    try:
        credential = credential_ptr.contents
        raw = ctypes.string_at(credential.CredentialBlob, credential.CredentialBlobSize)
        return raw.decode("utf-16-le").strip("\x00")
    finally:
        cred_free(credential_ptr)


def load_ollama_api_key() -> str | None:
    """Use per-process injection first, then the current user's credential store."""
    return os.environ.get("OLLAMA_API_KEY") or _load_from_windows_credential_manager()
