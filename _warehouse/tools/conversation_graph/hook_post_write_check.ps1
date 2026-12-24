# Real-time drift gate for the conversation knowledge graph.
# Fires as a PostToolUse hook on every Write|Edit. Reads the hook JSON from stdin,
# no-ops instantly for any file outside the graph's node folders, and only when a
# graph node file was just touched does it run check_index_sync.ps1 and surface a
# FAIL back into the SAME turn via hookSpecificOutput.additionalContext — so the
# agent that just wrote an unindexed node finds out now, not at the next /harvest.
#
# Genesis Holdings standing rule (2026-07-29, Guardian: "3X IS UNACCEPTABLE"):
# detection-after-the-fact is not enough for this class of drift. This is the
# real-time half of that fix; check_index_sync.ps1 remains the on-demand/scheduled half.

$ErrorActionPreference = 'Stop'

$stdin = [Console]::In.ReadToEnd()
try {
    $payload = $stdin | ConvertFrom-Json
} catch {
    exit 0  # malformed/empty stdin - never block the agent's turn over a hook parsing issue
}

$path = $payload.tool_input.file_path
if (-not $path) { $path = $payload.tool_response.filePath }
if (-not $path) { exit 0 }

$normalized = $path -replace '/', '\'
if ($normalized -notmatch 'conversation_graph\\(decisions|context|insights|methods|lessons)\\[^\\]+\.md$') {
    exit 0  # not a graph node file - nothing to check
}

$checkerPath = Join-Path $PSScriptRoot 'check_index_sync.ps1'
if (-not (Test-Path $checkerPath)) { exit 0 }  # checker itself missing - fail open, don't block

$ErrorActionPreference = 'Continue'
$output = & $checkerPath *>&1 | Out-String
$checkerExit = $LASTEXITCODE

if ($checkerExit -ne 0) {
    $context = "GRAPH INDEX/DISK DRIFT DETECTED right after this write to $path`n" +
               "This is the real-time drift gate, not the next scheduled /harvest check - fix it now, in this turn, before moving on.`n`n" +
               $output
    $result = @{
        hookSpecificOutput = @{
            hookEventName    = 'PostToolUse'
            additionalContext = $context
        }
        systemMessage = "Knowledge-graph drift gate: FAIL after write to $([System.IO.Path]::GetFileName($path))"
    }
    $result | ConvertTo-Json -Depth 6 -Compress
}

exit 0
