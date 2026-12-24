#!/usr/bin/env python3
"""Bridge Docker/WSL HTTP requests to the Windows Ollama listener.

Windows 10 WSL NAT can block Linux sockets to the Windows host even when a
Windows-native request succeeds.  This relay listens only on the Docker bridge
and invokes Windows PowerShell through WSL interop, so no additional LAN
firewall exposure is required.
"""

from __future__ import annotations

import argparse
import base64
import errno
import os
import subprocess
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


POWERSHELL = "/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe"
POWERSHELL_SCRIPT = r'''
$ErrorActionPreference = "Stop"
$meta = [Console]::In.ReadLine()
$parts = $meta.Split("`t", 2)
$method = $parts[0]
$uri = $parts[1]
$body = [Console]::In.ReadToEnd()
try {
$params = @{
    UseBasicParsing = $true
    Uri = $uri
    Method = $method
    TimeoutSec = 600
  }
  if (-not [string]::IsNullOrWhiteSpace($env:OLLAMA_API_KEY)) {
    $params.Headers = @{ Authorization = "Bearer $env:OLLAMA_API_KEY" }
  }
  if ($body.Length -gt 0) {
    $params.Body = $body
    $params.ContentType = "application/json"
  }
  $response = Invoke-WebRequest @params
  $bytes = [Text.Encoding]::UTF8.GetBytes([string]$response.Content)
  Write-Output ([string]$response.StatusCode)
  Write-Output ([Convert]::ToBase64String($bytes))
  exit 0
} catch {
  $status = 502
  if ($_.Exception.Response) {
    try { $status = [int]$_.Exception.Response.StatusCode } catch {}
  }
  $message = [Text.Encoding]::UTF8.GetBytes([string]$_.Exception.Message)
  Write-Output ([string]$status)
  Write-Output ([Convert]::ToBase64String($message))
  exit 0
}
'''


class RelayHandler(BaseHTTPRequestHandler):
    server_version = "OpenMonoOllamaRelay/1.0"

    def _forward(self) -> None:
        content_length = int(self.headers.get("Content-Length", "0"))
        body = self.rfile.read(content_length) if content_length else b""
        # Ollama Cloud calls are reachable from elevated Windows PowerShell,
        # while the local Ollama process may be blocked from opening that
        # outbound socket. Keep discovery local, but send chat completions
        # directly to the authenticated cloud endpoint.
        base = (
            self.server.cloud_target
            if self.command == "POST" and self.path.startswith("/v1/chat/completions")
            else self.server.target
        )
        target = f"{base.rstrip('/')}{self.path}"
        request = (self.command + "\t" + target + "\n").encode("utf-8") + body
        try:
            result = subprocess.run(
                [POWERSHELL, "-NoProfile", "-NonInteractive", "-Command", POWERSHELL_SCRIPT],
                input=request,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                check=False,
                timeout=620,
            )
            lines = result.stdout.splitlines()
            status = int(lines[0].decode("ascii")) if lines else 502
            payload = base64.b64decode(lines[1]) if len(lines) > 1 else b"relay failed"
        except (OSError, subprocess.SubprocessError, ValueError) as exc:
            status, payload = 502, str(exc).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    do_GET = _forward
    do_POST = _forward

    def log_message(self, fmt: str, *args: object) -> None:
        print(fmt % args, flush=True)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--bind", default="172.18.0.1")
    parser.add_argument("--port", type=int, default=11436)
    parser.add_argument("--target", default="http://172.17.32.1:11435")
    parser.add_argument("--cloud-target", default="https://ollama.com")
    args = parser.parse_args()
    server = None
    for attempt in range(60):
        try:
            server = ThreadingHTTPServer((args.bind, args.port), RelayHandler)
            break
        except OSError as exc:
            if exc.errno != errno.EADDRNOTAVAIL or attempt == 59:
                raise
            print(f"Relay bind address {args.bind} is not ready; retrying ({attempt + 1}/60).", flush=True)
            time.sleep(1)
    assert server is not None
    server.target = args.target
    server.cloud_target = args.cloud_target
    print(f"Ollama relay listening on {args.bind}:{args.port} -> {args.target}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
