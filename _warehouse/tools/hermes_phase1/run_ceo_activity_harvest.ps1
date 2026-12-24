param(
    [string]$PacketPath = "docs/HERMES_CEO_ACTIVITY_HARVEST_PACKET_2026-08-11.md",
    [string]$Title = "CEO-delegated activity harvest and leverage review",
    [string]$OutPath = "docs/HERMES_CEO_ACTIVITY_HARVEST_REPORT_2026-08-11.md",
    [string]$Stage = "Stage 02 Execute",
    [string]$Node = "genesis_holdings",
    [string]$Level = "HOLDING"
)

$repoRoot = Split-Path -Parent (Split-Path -Parent (Split-Path -Parent $PSScriptRoot))
$fullPacketPath = if ([System.IO.Path]::IsPathRooted($PacketPath)) { $PacketPath } else { Join-Path $repoRoot $PacketPath }

if (-not (Test-Path $fullPacketPath)) {
    throw "Packet file not found: $fullPacketPath"
}

$pythonArgs = @(
    "_warehouse\tools\hermes_phase1\hermes_task.py",
    "--title", $Title,
    "--stage", $Stage,
    "--node", $Node,
    "--level", $Level,
    "--out", $OutPath,
    "--context-file", $PacketPath,
    "--context-variable", "ACTIVITY_PACKET",
    "Execute the bounded CEO activity harvest using the selected ACTIVITY_PACKET variable. Return the report only."
)

python @pythonArgs
