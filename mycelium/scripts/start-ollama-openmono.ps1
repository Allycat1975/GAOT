# Requires -RunAsAdministrator
[CmdletBinding()]
param(
    [string]$HostAddress = '172.17.32.1:11435'
)

$ErrorActionPreference = 'Stop'
$ollama = (Get-Command ollama.exe -ErrorAction Stop).Source
Get-Process -Name ollama -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
$env:OLLAMA_HOST = $HostAddress
Write-Host "Starting Ollama on $HostAddress. Keep this Administrator window open."
& $ollama serve
