#!/usr/bin/env python3
"""Install/update the Ollama key in Windows Credential Manager without echoing it."""
from __future__ import annotations

import ctypes
import argparse
import getpass
import os
import sys
from ctypes import wintypes

from ollama_credential import CREDENTIAL_TARGET, CRED_TYPE_GENERIC
from ollama_credential import load_ollama_api_key

CRED_PERSIST_LOCAL_MACHINE = 2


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


def store(secret: str) -> None:
    if os.name != "nt":
        raise RuntimeError("Windows Credential Manager is only available on Windows.")
    blob = secret.encode("utf-16-le")
    blob_buffer = (ctypes.c_ubyte * len(blob)).from_buffer_copy(blob)
    credential = _CREDENTIALW()
    credential.Type = CRED_TYPE_GENERIC
    credential.TargetName = CREDENTIAL_TARGET
    credential.Comment = "Ollama API key for the Genesis Hermes worker"
    credential.CredentialBlobSize = len(blob)
    credential.CredentialBlob = ctypes.cast(blob_buffer, ctypes.POINTER(ctypes.c_ubyte))
    credential.Persist = CRED_PERSIST_LOCAL_MACHINE
    credential.UserName = os.environ.get("USERNAME", "Genesis Hermes")

    advapi32 = ctypes.WinDLL("Advapi32.dll")
    cred_write = advapi32.CredWriteW
    cred_write.argtypes = [ctypes.POINTER(_CREDENTIALW), wintypes.DWORD]
    cred_write.restype = wintypes.BOOL
    if not cred_write(ctypes.byref(credential), 0):
        raise ctypes.WinError()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--verify-store", action="store_true")
    args = parser.parse_args()
    if args.verify_store:
        os.environ.pop("OLLAMA_API_KEY", None)
        stored = load_ollama_api_key()
        if not stored:
            sys.exit("ERROR: Credential Manager entry could not be loaded.")
        print(f"Credential Manager load OK for {CREDENTIAL_TARGET} (length {len(stored)}).")
        return
    secret = os.environ.get("OLLAMA_API_KEY") or getpass.getpass("Ollama API key: ")
    if not secret:
        sys.exit("ERROR: no key supplied.")
    store(secret)
    print(f"Credential stored for the current Windows user as: {CREDENTIAL_TARGET}")


if __name__ == "__main__":
    main()
