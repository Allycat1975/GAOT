<#
Daily extraction + bounded Hermes/RLM conversion wrapper.

Task Scheduler acceptance contract: any extraction/conversion failure is non-zero.
The converter requires a per-file, SHA-256-bound export-approval manifest and then
sanitizes common credentials/personal identifiers before any bounded Hermes/RLM call.
Without that evidence, queue files remain local for Codex/human review.
#>
param(
    [int]$ConversionLimit = 3
)

$ErrorActionPreference = "Stop"
$RootDir = "C:\Users\Laurien\Downloads\genesis_holdings"
$ToolDir = Join-Path $RootDir "_warehouse\tools\conversation_graph"
$QueueDir = Join-Path $RootDir "_warehouse\knowledge\conversation_graph\harvest_queue"
$GraphDir = Join-Path $RootDir "_warehouse\knowledge\conversation_graph"
$LogDir = Join-Path $ToolDir "logs"
$LogFile = Join-Path $LogDir ("knowledge_harvest_{0}.log" -f (Get-Date -Format "yyyy-MM-dd"))

foreach ($scope in 'Machine','User') {
    try {
        [Environment]::GetEnvironmentVariables($scope).GetEnumerator() | ForEach-Object {
            if ($_.Key -ieq 'PATH') { return }
            Set-Item -Path "Env:$($_.Key)" -Value $_.Value -ErrorAction SilentlyContinue
        }
    } catch {}
}
$machinePath = [Environment]::GetEnvironmentVariable('PATH','Machine')
$userPath = [Environment]::GetEnvironmentVariable('PATH','User')
$env:PATH = "$machinePath;$userPath"
$pythonExe = (Get-Command python -ErrorAction Stop).Source

if (-not (Test-Path -LiteralPath $LogDir)) {
    New-Item -ItemType Directory -Path $LogDir -Force | Out-Null
}

try {
    "[$((Get-Date).ToString('yyyy-MM-dd HH:mm:ss'))] Starting extraction" | Out-File -LiteralPath $LogFile -Encoding utf8
    & (Join-Path $ToolDir "batch-harvest.ps1") 2>&1 | Out-File -LiteralPath $LogFile -Append -Encoding utf8

    "[$((Get-Date).ToString('yyyy-MM-dd HH:mm:ss'))] Starting bounded conversion (limit $ConversionLimit)" | Out-File -LiteralPath $LogFile -Append -Encoding utf8
    & $pythonExe (Join-Path $ToolDir "harvest_convert_ollama.py") --queue-dir $QueueDir --graph-dir $GraphDir --limit $ConversionLimit 2>&1 |
        Out-File -LiteralPath $LogFile -Append -Encoding utf8
    if ($LASTEXITCODE -ne 0) {
        throw "harvest_convert_ollama.py returned exit code $LASTEXITCODE"
    }
    $remaining = @(Get-ChildItem -LiteralPath $QueueDir -File -ErrorAction SilentlyContinue |
        Where-Object { $_.Name -match '^(QUEUE_|HERMES_|CEO_DELEGATED_)' })
    if ($remaining.Count -gt 0) {
        "[$((Get-Date).ToString('yyyy-MM-dd HH:mm:ss'))] PARTIAL - capture succeeded; $($remaining.Count) queue file(s) remain behind the export-approval gate" |
            Out-File -LiteralPath $LogFile -Append -Encoding utf8
        exit 2
    }
    "[$((Get-Date).ToString('yyyy-MM-dd HH:mm:ss'))] SUCCESS - capture and conversion complete" | Out-File -LiteralPath $LogFile -Append -Encoding utf8
    exit 0
} catch {
    "[$((Get-Date).ToString('yyyy-MM-dd HH:mm:ss'))] FAILED - $($_.Exception.Message)" | Out-File -LiteralPath $LogFile -Append -Encoding utf8
    exit 1
}
