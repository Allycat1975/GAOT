# batch-harvest.ps1 - Genesis Holdings Knowledge Graph: Full System Harvester
# Processes ALL unharvested sessions across ALL Genesis workspaces.
# Output: harvest_queue/QUEUE_<timestamp>.md + .harvest_state timestamp file
#
# Usage:
#   .\batch-harvest.ps1                         Process sessions since last run
#   .\batch-harvest.ps1 -Force                  Reprocess all sessions (full history)
#   .\batch-harvest.ps1 -Workspace temenos      Single workspace only
#   .\batch-harvest.ps1 -DryRun                 Show what would be processed
#   .\batch-harvest.ps1 -Since "2026-06-16"     Override cutoff date
#
# After running: paste the generated QUEUE file into a genesis_holdings Claude session.
# Say: "Convert the harvest queue to knowledge nodes."

param(
    [string]$Since,
    [switch]$Force,
    [string]$Workspace,
    [switch]$DryRun,
    [int]$MinLines = 50
)

$graphRoot   = "C:\Users\Laurien\Downloads\genesis_holdings\_warehouse\knowledge\conversation_graph"
$repoRoot    = "C:\Users\Laurien\Downloads\genesis_holdings"
$queueDir    = "$graphRoot\harvest_queue"
$stateFile   = "$graphRoot\.harvest_state"
$beadsDir    = "C:\Users\Laurien\Downloads\genesis_holdings\_beads"
$beadsImporter = Join-Path $repoRoot "_warehouse\tools\conversation_graph\import_chat_session.py"
$routingResolver = Join-Path $repoRoot "_warehouse\tools\system_health\routing_registry.py"
$projectBase = "C:\Users\Laurien\.claude\projects\"

$wsMap = @{
    "genesis_holdings" = "${projectBase}c--Users-Laurien-Downloads-genesis-holdings"
    "temenos"          = "${projectBase}c--Users-Laurien-Downloads-Temenos-Platform"
    "agora"            = "${projectBase}c--Users-Laurien-Downloads-AGORA"
    "ip_access"        = "${projectBase}c--Users-Laurien-Downloads-IP-ACCESS-build-Pheromind-IP-ACCESS-1-6-2025"
    "jvc"              = "${projectBase}c--Users-Laurien-Downloads-JVC-Paperclip-Company"
    "research"         = "${projectBase}c--Users-Laurien-Downloads-Research"
}

$decisionKw = @('APPROVED','RESOLVED','DECISION','CONFIRMED','BK-D','GC-D','RB-D','G-1','G-2','G-3','G-4','G-5','G-6','DEC-0','WB-0','Guardian approved')
$contextKw  = @('STATUS:','LIVE','COMPLETE','BUILT','DEPLOYED','mainnet','221/221','135/135','iteration ','converged','lines of code','test.*pass')
$insightKw  = @('key insight','realised','this means','most important','critical path','root cause')
$lessonKw   = @('mistake','error','wrong','lesson:','should have','was incorrect','corrected','turns out')

# --- Index/filesystem sync check (additive, informational at Extract stage) --
# Runs on every path out of this script, including the common "nothing new today"
# fast exit - the daily 06:00 scheduled task hits that path most days, and the
# index has drifted out of sync with on-disk nodes at least three times without
# anyone noticing for a while, so the check should not depend on a full Convert
# pass happening to run it. Never changes this script's own exit code: Extract
# succeeding is independent of whether the index (a Convert-stage artifact) is
# currently in sync.
function Invoke-IndexSyncCheck {
    $checkScript = Join-Path $PSScriptRoot "check_index_sync.ps1"
    if (-not (Test-Path $checkScript)) { return }
    Write-Host ""
    Write-Host "--- Index/filesystem sync check (informational at Extract stage) ---"
    & $checkScript
    if ($LASTEXITCODE -ne 0) {
        Write-Host ""
        Write-Host "NOTE: the check above found index/filesystem drift. This does not block" -ForegroundColor Yellow
        Write-Host "Extract, but it MUST be resolved during the next Convert pass (see" -ForegroundColor Yellow
        Write-Host "check_index_sync.ps1, or /harvest Convert Step 6)." -ForegroundColor Yellow
    }
}

function Get-CutoffDate {
    if ($Force) { return [DateTime]"2026-01-01" }
    if ($Since) { return [DateTime]$Since }
    if (Test-Path $stateFile) {
        try { return [DateTime](Get-Content $stateFile -Raw).Trim() } catch {}
    }
    return [DateTime]"2026-06-16"
}

function Get-SigType([string]$t) {
    foreach ($k in $decisionKw) { if ($t -match $k) { return "DECISION" } }
    foreach ($k in $contextKw)  { if ($t -match $k) { return "CONTEXT"  } }
    foreach ($k in $insightKw)  { if ($t -match $k) { return "INSIGHT"  } }
    foreach ($k in $lessonKw)   { if ($t -match $k) { return "LESSON"   } }
    return $null
}

$cutoff = Get-CutoffDate
Write-Host ""
Write-Host "Genesis Holdings - Batch Knowledge Harvester"
Write-Host "Cutoff: $($cutoff.ToString('yyyy-MM-dd HH:mm'))"

$wsKeys = if ($Workspace) { @($Workspace) } else { $wsMap.Keys }

$toProcess = @()
foreach ($wsName in $wsKeys) {
    $wsPath = $wsMap[$wsName]
    if (-not $wsPath -or -not (Test-Path $wsPath)) { continue }
    $sessions = Get-ChildItem "$wsPath\*.jsonl" -ErrorAction SilentlyContinue |
        Where-Object { $_.LastWriteTime -gt $cutoff -and $_.Length -gt 2000 } |
        Sort-Object LastWriteTime
    foreach ($s in $sessions) {
        $toProcess += [PSCustomObject]@{ File=$s; WsName=$wsName; Date=$s.LastWriteTime }
    }
}

Write-Host "Sessions to process: $($toProcess.Count)"
if ($toProcess.Count -eq 0) { Write-Host "Nothing new. Graph is current."; Invoke-IndexSyncCheck; exit 0 }

if ($DryRun) {
    foreach ($s in $toProcess) {
        $d = $s.Date.ToString("MM-dd HH:mm")
        $n = $s.File.BaseName.Substring(0, 8)
        Write-Host "  WOULD: $($s.WsName) [$d] $n"
    }
    exit 0
}

$pythonExe = (Get-Command python -ErrorAction Stop).Source
if (-not (Test-Path -LiteralPath $beadsImporter -PathType Leaf)) {
    throw "Canonical Beads chat importer is missing: $beadsImporter"
}

$allSignals = [System.Collections.Generic.List[object]]::new()
$sessionBeads = [System.Collections.Generic.List[object]]::new()
$deliverables = [System.Collections.Generic.List[object]]::new()   # ceo-operational-awareness 4.1 (auto capture)
$sessionCount = 0

# Route a produced deliverable to the owning company's CEO (by WHO IT IS FOR — 4.3). Default = workspace CEO.
$wsCeoMap = @{
    genesis_holdings = 'ceo_genesis_holdings'; ip_access = 'ceo_platform_web3'
    temenos = 'ceo_temenos'; agora = 'ceo_agora_protocol'; jvc = 'ceo_lex'; research = 'ceo_genesis_holdings'
}
# Route by WHO THE WORK IS FOR (4.3): infer owner from the artifact PATH, not the session's workspace.
function Get-DeliverableOwner([string]$p, [string]$wsDefault) {
    if (-not (Test-Path -LiteralPath $routingResolver -PathType Leaf)) {
        throw "Canonical owner routing resolver is missing: $routingResolver"
    }
    $routeOutput = & $pythonExe $routingResolver --root $repoRoot --path $p --workspace-default $wsDefault 2>&1
    if ($LASTEXITCODE -ne 0) {
        throw "Owner routing failed closed for '$p': $($routeOutput -join ' ')"
    }
    try {
        $route = ($routeOutput -join "`n") | ConvertFrom-Json
    } catch {
        throw "Owner routing returned invalid JSON for '$p': $($routeOutput -join ' ')"
    }
    if (-not $route.owner) {
        throw "Owner routing returned no owner for '$p'"
    }
    return [string]$route.owner
}
# A file WRITE is only a "deliverable" if it's real product/output — not the plumbing that runs the system.
function Is-Deliverable([string]$p) {
    if (-not $p) { return $false }
    $p = $p -replace '/','\'
    if ($p -notmatch '\.(md|html|pdf|docx|sol|ts|tsx|py|ps1|json|png|jpg|mp4|csv|xlsx)$') { return $false }
    foreach ($ex in '\_warehouse\','\.claude\','\_beads\','harvest_queue','\_inventory\','\logs\',
                    '\node_modules\','\.harvest_state','\scratchpad\','\AppData\Local\Temp\','MORNING_BRIEFING',
                    'AGGREGATE_LATEST','\.git\','QUEUE_') {
        if ($p -like "*$ex*") { return $false }
    }
    return $true
}

foreach ($s in $toProcess) {
    $lines = Get-Content $s.File.FullName -ErrorAction SilentlyContinue
    if (-not $lines -or $lines.Count -lt $MinLines) { continue }
    $seen = @{}
    $cnt = 0
    $typeCounts = @{ DECISION = 0; CONTEXT = 0; INSIGHT = 0; LESSON = 0 }
    $sessDeliv = @{}   # dedupe produced file paths within this session
    foreach ($line in $lines) {
        try {
            $obj = $line | ConvertFrom-Json -ErrorAction SilentlyContinue
            if (-not $obj -or ($obj.type -ne 'user' -and $obj.type -ne 'assistant')) { continue }
            $role = $obj.message.role
            $content = $obj.message.content
            # Deliverable capture: a Write/Edit tool_use IS the production event (no keyword needed).
            if ($content -is [array]) {
                foreach ($blk in $content) {
                    if ($blk.type -eq 'tool_use' -and $blk.name -in @('Write','Edit','NotebookEdit')) {
                        $fp = $blk.input.file_path
                        if ((Is-Deliverable $fp) -and -not $sessDeliv.ContainsKey($fp)) { $sessDeliv[$fp] = $true }
                    }
                }
            }
            $text = if ($content -is [array]) {
                ($content | Where-Object { $_.type -eq 'text' } | ForEach-Object { $_.text }) -join " "
            } elseif ($content -is [string]) { $content } else { "" }
            $text = ($text -replace '<[^>]+>','') -replace '\s+',' '
            $text = $text.Trim()
            if ($text.Length -lt 60 -or ($text -match '^This session is being continued')) { continue }
            $sigType = Get-SigType $text
            if (-not $sigType) { continue }
            $key = $text.Substring(0, [Math]::Min(50, $text.Length))
            if ($seen.ContainsKey($key)) { continue }
            $seen[$key] = $true
            $truncated = if ($text.Length -gt 500) { $text.Substring(0,500) + "..." } else { $text }
            $roleLabel = if ($role -eq 'user') { 'GUARDIAN' } else { 'CLAUDE' }
            $allSignals.Add([PSCustomObject]@{
                Type=$sigType; Role=$roleLabel; Text=$truncated
                WsName=$s.WsName; Date=$s.Date.ToString("yyyy-MM-dd")
                Session=$s.File.BaseName.Substring(0,8)
            })
            $typeCounts[$sigType]++
            $cnt++
        } catch { continue }
    }
    # Retain the actual user/assistant message stream in canonical Beads before any
    # queue conversion. The legacy session bead below is only a domain summary projection.
    $importOutput = & $pythonExe $beadsImporter --root $repoRoot --session-path $s.File.FullName --workspace $s.WsName 2>&1
    if ($LASTEXITCODE -ne 0) {
        throw "canonical Beads import failed for '$($s.File.Name)': $($importOutput -join ' ')"
    }
    $d = $s.Date.ToString("MM-dd")
    $n = $s.File.BaseName.Substring(0, 8)
    Write-Host "  $($s.WsName) [$d] $n -> $cnt signals, $($sessDeliv.Count) deliverables"
    $sessionCount++
    if ($cnt -gt 0) {
        $sessionBeads.Add([PSCustomObject]@{
            WsName = $s.WsName; Date = $s.Date.ToString("yyyy-MM-dd")
            SessionId = $s.File.BaseName; Short = $s.File.BaseName.Substring(0,8)
            Count = $cnt; Types = $typeCounts.Clone()
        })
    }
    $wsDefault = if ($wsCeoMap.ContainsKey($s.WsName)) { $wsCeoMap[$s.WsName] } else { 'ceo_genesis_holdings' }
    foreach ($fp in $sessDeliv.Keys) {
        $deliverables.Add([PSCustomObject]@{
            Path = $fp; Owner = (Get-DeliverableOwner $fp $wsDefault); WsName = $s.WsName
            Date = $s.Date.ToString("yyyy-MM-dd"); Session = $s.File.BaseName.Substring(0,8)
        })
    }
}

Write-Host ""
Write-Host "Total: $($allSignals.Count) signals from $sessionCount sessions"
if ($allSignals.Count -eq 0) { Write-Host "No signals found."; Invoke-IndexSyncCheck; exit 0 }

if (-not (Test-Path $queueDir)) { New-Item -ItemType Directory -Path $queueDir -Force | Out-Null }
$ts = Get-Date -Format "yyyy-MM-dd_HHmm"
$queueFile = "$queueDir\QUEUE_$ts.md"

$output = [System.Collections.Generic.List[string]]::new()
$output.Add("# KNOWLEDGE GRAPH HARVEST QUEUE")
$output.Add("## Generated: $(Get-Date -Format 'yyyy-MM-dd HH:mm')")
$output.Add("## Sessions: $sessionCount | Signals: $($allSignals.Count)")
$output.Add("## Action: Paste into genesis_holdings Claude session. Say: Convert harvest queue to knowledge nodes.")
$output.Add("")
$output.Add("---")
$output.Add("")

foreach ($type in @('DECISION','CONTEXT','INSIGHT','LESSON')) {
    $typeSignals = @($allSignals | Where-Object { $_.Type -eq $type })
    if ($typeSignals.Count -eq 0) { continue }
    $output.Add("## $type ($($typeSignals.Count))")
    $output.Add("")
    $wsGroups = $typeSignals | Group-Object WsName
    foreach ($grp in $wsGroups) {
        $output.Add("### $($grp.Name)")
        foreach ($sig in $grp.Group) {
            $output.Add("**[$($sig.Role)] $($sig.Session) $($sig.Date)**")
            $output.Add($sig.Text)
            $output.Add("")
        }
    }
    $output.Add("---")
    $output.Add("")
}

$output | Out-File $queueFile -Encoding utf8
(Get-Date -Format "yyyy-MM-dd HH:mm:ss") | Out-File $stateFile -Encoding utf8 -NoNewline

# --- R4: chat -> Beads bridge -------------------------------------------------
# Every harvested chat session also writes a standard Bead (domain audit trail),
# per architecture Principle 5 (Accountability by Default) + Section 5.5 (Beads<->
# Paperclip bridge). One Bead per session; idempotent (skips if the session's Bead
# already exists). paperclip_issue_id is left unlinked until Paperclip cross-refs it.
if (-not (Test-Path $beadsDir)) { New-Item -ItemType Directory -Path $beadsDir -Force | Out-Null }
$beadsWritten = 0
$levelMap = @{ genesis_holdings='HOLDING'; agora='COMPANY'; lex='COMPANY'; jvc='COMPANY'; ip_access='GROUP'; temenos='GROUP'; research='PROJECT' }
foreach ($sb in $sessionBeads) {
    $level = if ($levelMap.ContainsKey($sb.WsName)) { $levelMap[$sb.WsName] } else { 'SESSION' }
    $hash  = $sb.SessionId.Substring(0,8)
    $beadFile = "$beadsDir\$($sb.Date)_SESSION_$($sb.WsName)_$hash.md"
    if (Test-Path $beadFile) { continue }   # idempotent — one Bead per session
    $tags = @("chat-harvest", $sb.WsName)
    foreach ($k in $sb.Types.Keys) { if ($sb.Types[$k] -gt 0) { $tags += $k.ToLower() } }
    $bead = @"
---
id: $($sb.SessionId)
level: $level
node: $($sb.WsName)
source: conversation-session
paperclip_issue_id: (unlinked)
paperclip_run_id: (unlinked)
session_id: $($sb.SessionId)
timestamp: $($sb.Date)T00:00:00Z
priority: normal
tags: [$($tags -join ', ')]
---

Chat session $hash ($($sb.WsName), $($sb.Date)) harvested into the conversation
knowledge graph: $($sb.Count) signals captured
(DECISION=$($sb.Types.DECISION), CONTEXT=$($sb.Types.CONTEXT), INSIGHT=$($sb.Types.INSIGHT), LESSON=$($sb.Types.LESSON)).
Knowledge nodes distilled from these signals live in
_warehouse/knowledge/conversation_graph/. This Bead is the domain-audit
cross-reference for that session (Beads<->graph bridge, R4).
"@
    $bead | Out-File $beadFile -Encoding utf8
    $beadsWritten++
}
Write-Host "Beads written (chat->Beads bridge): $beadsWritten"

# --- ceo-operational-awareness 4.1: auto deliverable capture -----------------
# Every produced file (Write/Edit) becomes a PROVISIONAL deliverable candidate in the CEO's
# inventory queue, routed by owning CEO. A CEO confirms candidates into their ledger (keeps the
# J.7-gated discipline). This is the anti-miss primitive: a file written IS the deliverable signal.
if ($deliverables.Count -gt 0) {
    $invQueueDir = "C:\Users\Laurien\Downloads\genesis_holdings\_inventory\_queue"
    if (-not (Test-Path $invQueueDir)) { New-Item -ItemType Directory -Path $invQueueDir -Force | Out-Null }
    $invFile = "$invQueueDir\DELIVERABLES_$ts.md"
    $io = [System.Collections.Generic.List[string]]::new()
    $io.Add("# DELIVERABLE CANDIDATES (auto-captured $(Get-Date -Format 'yyyy-MM-dd HH:mm'))")
    $io.Add("## $($deliverables.Count) produced files. Owning CEO confirms into _inventory/<ceo>_INVENTORY.md (status PRODUCED). ceo-operational-awareness 4.1.")
    $io.Add("")
    foreach ($grp in ($deliverables | Group-Object Owner)) {
        $io.Add("### owner: $($grp.Name)")
        foreach ($dv in ($grp.Group | Sort-Object Path -Unique)) {
            $io.Add("- [ ] ``$($dv.Path)`` — produced $($dv.Date) (session $($dv.Session), $($dv.WsName))")
        }
        $io.Add("")
    }
    $io | Out-File $invFile -Encoding utf8
    Write-Host "Deliverable candidates written: $($deliverables.Count) -> $invFile"

    # Guardian approved ceo-operational-awareness Section 4.1 on 2026-08-15:
    # mechanically register the batch in each owning CEO's ledger. The CEO still
    # owns item-level triage and all transitions after PRODUCED.
    $inventorySync = "C:\Users\Laurien\Downloads\genesis_holdings\_warehouse\tools\inventory\sync_inventory_queue.ps1"
    & $inventorySync -QueueFile $invFile
}

Write-Host "Queue written to: $queueFile"
Write-Host "State updated: $stateFile"
Write-Host ""
Write-Host "Next step: open genesis_holdings Claude session and say:"
Write-Host "  Convert the harvest queue at $queueFile to knowledge nodes."

Invoke-IndexSyncCheck
