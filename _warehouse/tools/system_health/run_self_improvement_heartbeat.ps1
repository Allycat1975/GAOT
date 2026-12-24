param(
    [switch]$ValidationOnly
)

$ErrorActionPreference = "Stop"
$root = (Resolve-Path (Join-Path $PSScriptRoot "..\..\..")).Path
$loop = Join-Path $PSScriptRoot "self_improvement_loop.py"
$preflight = Join-Path $PSScriptRoot "system_preflight.py"
$preflightEvidence = Join-Path $root "_warehouse\system_improvement\preflight_latest.json"
$python = (Get-Command python -ErrorAction Stop).Source

if (-not (Test-Path -LiteralPath $loop -PathType Leaf)) {
    throw "Self-improvement loop is missing: $loop"
}
if (-not (Test-Path -LiteralPath $preflight -PathType Leaf)) {
    throw "System preflight is missing: $preflight"
}

if ($ValidationOnly) {
    Write-Host "VALIDATION OK: heartbeat runner and persistent loop are present. No state changed."
    exit 0
}

# The heartbeat is model-free but must still observe the whole control plane. Preserve the JSON
# snapshot for the next operator/briefing pass; a blocked snapshot is not converted into a false
# success, but the goal heartbeat still runs so stalled work can be surfaced.
$preflightOutput = & $python $preflight --root $root --json 2>&1
$preflightExit = $LASTEXITCODE
$evidenceDir = Split-Path -Parent $preflightEvidence
New-Item -ItemType Directory -Path $evidenceDir -Force | Out-Null
$preflightOutput | Out-File -LiteralPath $preflightEvidence -Encoding utf8

& $python $loop --root $root --heartbeat
$loopExit = $LASTEXITCODE
if ($loopExit -ne 0) { exit $loopExit }
if ($preflightExit -ne 0) {
    Write-Warning "Genesis preflight reported blockers; see $preflightEvidence"
    exit 2
}
exit 0
