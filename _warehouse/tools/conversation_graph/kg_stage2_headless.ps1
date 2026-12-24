# KG Stage 2 — Headless nightly conversion runner
# Scheduled task: "Genesis KG Stage 2 Convert" — runs 22:30 daily AFTER Stage 1 harvest (06:00)
# Role: reads unprocessed QUEUE files produced by batch-harvest.ps1, commissions DeepSeek
#       via kg_convert_worker.py, then leaves output in pending_nodes for explicit review.
# No graph promotion occurs unattended. Acceptance requires a reviewer receipt and preserves the
# pending source; this prevents the old move-and-delete behaviour.

param(
    [string]$LogDir = "C:\Users\Laurien\Downloads\genesis_holdings\_warehouse\tools\conversation_graph\logs"
)

$ErrorActionPreference = "Stop"
$Here = "C:\Users\Laurien\Downloads\genesis_holdings\_warehouse\tools\conversation_graph"
$QueueDir = "C:\Users\Laurien\Downloads\genesis_holdings\_warehouse\knowledge\conversation_graph\harvest_queue"
$PendingDir = Join-Path $QueueDir "pending_nodes"
$LogDir = if ($LogDir) { $LogDir } else { "$Here\logs" }
New-Item -ItemType Directory -Force $LogDir | Out-Null

$timestamp = (Get-Date).ToString("yyyy-MM-dd_HHmm")
$logFile   = "$LogDir\kg_stage2_$timestamp.log"

function Log($msg) {
    $line = "[$((Get-Date).ToString('HH:mm:ss'))] $msg"
    Write-Output $line
    Add-Content -Path $logFile -Value $line -Encoding UTF8
}

Log "=== KG Stage 2 Headless Conversion ==="
Log "Log: $logFile"

# Count unprocessed files
$unprocessed = @(Get-ChildItem $QueueDir -File -ErrorAction SilentlyContinue |
    Where-Object { $_.Name -match "^(QUEUE_|GENESIS_MYCELIUM_|CEO_DELEGATED_)" })

Log "Unprocessed queue files: $($unprocessed.Count)"

if ($unprocessed.Count -eq 0) {
    $existingPending = @(Get-ChildItem $PendingDir -Filter "*.md" -File -ErrorAction SilentlyContinue)
    if ($existingPending.Count -gt 0) {
        Log "No new queue files; $($existingPending.Count) pending nodes remain behind approval_required."
        exit 2
    }
    Log "Nothing to convert. Exiting."
    exit 0
}

# Run conversion worker (DeepSeek)
Log "Running kg_convert_worker.py..."
$convertOut = & python "$Here\kg_convert_worker.py" 2>&1
$convertOut | ForEach-Object { Log "  $_" }

if ($LASTEXITCODE -ne 0 -and $LASTEXITCODE -ne $null) {
    Log "ERROR: kg_convert_worker.py exited $LASTEXITCODE"
    exit 1
}

# Count pending nodes produced
$pending = @(Get-ChildItem "$QueueDir\pending_nodes" -File -ErrorAction SilentlyContinue)
Log "Pending nodes produced: $($pending.Count)"

if ($pending.Count -eq 0) {
    Log "No nodes produced. Check convert worker output above."
    exit 0
}

# Preview pending — explicit review is required before promotion
Log "Running kg_accept_nodes.py in review-preview mode..."
$acceptOut = & python "$Here\kg_accept_nodes.py" 2>&1
$acceptOut | ForEach-Object { Log "  $_" }

Log "Conversion produced pending nodes; pending nodes remain behind approval_required. No graph promotion performed."
exit 2
