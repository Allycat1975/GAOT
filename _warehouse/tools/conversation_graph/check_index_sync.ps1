# check_index_sync.ps1 - Genesis Holdings Knowledge Graph: Index/Filesystem Drift Gate
#
# Catches the recurring failure the Guardian flagged as "3X IS UNACCEPTABLE" (16/07/2026,
# 23-24/07/2026, 29/07/2026): node .md files get written to decisions/context/insights/
# methods/lessons WITHOUT a corresponding entry in CONVERSATION_GRAPH_INDEX.md, and drift
# for weeks before anyone notices.
#
# WHAT THIS CHECKS
#   1. UNINDEXED FILES: every node .md file under the 5 node-type folders must be discoverable
#      from CONVERSATION_GRAPH_INDEX.md, either:
#        (a) directly - a markdown link `(type/slug.md)` in one of the index's tables, or
#        (b) indirectly - named inside a "sub-index" node file (e.g. context/pkb-INDEX.md,
#            context/deepdive-INDEX.md) that is itself directly linked from the main index.
#            This is a real, existing, Guardian-documented convention (the pkb-*/deepdive-*/
#            targetmap-* layers use it) - this script models it rather than inventing a new
#            indexing scheme, per the constraint not to restructure the graph.
#      A file that is neither (a) nor (b) is reported as UNINDEXED - this is the exact drift
#      pattern that has recurred 3 times.
#   2. BROKEN LINKS: every direct link in the main index must point at a file that exists on disk
#      (the inverse problem - index claims a node that isn't there).
#   3. TOTAL_NODES MISMATCH: the index frontmatter's `total_nodes:` figure must equal the true
#      on-disk file count across the 5 folders.
#
# EXIT CODE: 0 = clean (safe to use as a CI-style gate). 1 = drift found (prints a ⚠️ FAIL banner).
#
# USAGE
#   .\check_index_sync.ps1              Full report
#   .\check_index_sync.ps1 -Quiet       Summary + banner only (for wiring into other scripts)
#
# Convention matches batch-harvest.ps1 in this same folder (hardcoded graph root, Write-Host
# reporting, PS 5.1 compatible - no external modules).

param(
    [switch]$Quiet
)

$graphRoot = "C:\Users\Laurien\Downloads\genesis_holdings\_warehouse\knowledge\conversation_graph"
$indexFile = "$graphRoot\CONVERSATION_GRAPH_INDEX.md"
$nodeTypes = @('decisions', 'context', 'insights', 'methods', 'lessons')

Write-Host ""
Write-Host "Genesis Holdings - Conversation Graph Index/Filesystem Sync Check"
Write-Host "Graph root: $graphRoot"
Write-Host ""

if (-not (Test-Path $indexFile)) {
    Write-Host "############################################" -ForegroundColor Red
    Write-Host "# ⚠️  FAIL - CONVERSATION_GRAPH_INDEX.md NOT FOUND #" -ForegroundColor Red
    Write-Host "############################################" -ForegroundColor Red
    exit 1
}

$indexText = Get-Content $indexFile -Raw

# --- 1. Enumerate every node file on disk -------------------------------------
$allFiles = New-Object System.Collections.Generic.List[object]
foreach ($type in $nodeTypes) {
    $dir = Join-Path $graphRoot $type
    if (-not (Test-Path $dir)) { continue }
    Get-ChildItem -Path $dir -Filter '*.md' -File | ForEach-Object {
        $allFiles.Add([PSCustomObject]@{
            Type     = $type
            Slug     = $_.BaseName
            RelPath  = "$type/$($_.Name)"
            FullPath = $_.FullName
        })
    }
}
$totalOnDisk = $allFiles.Count

# --- 2. Extract every direct index link: (type/slug.md) -----------------------
$typeAlt = ($nodeTypes -join '|')
$linkPattern = "\(($typeAlt)/([A-Za-z0-9._\-]+)\.md\)"
$directLinks = New-Object System.Collections.Generic.HashSet[string]
foreach ($m in [regex]::Matches($indexText, $linkPattern)) {
    $directLinks.Add("$($m.Groups[1].Value)/$($m.Groups[2].Value)") | Out-Null
}

# --- 3. Identify sub-index files -----------------------------------------------
# A sub-index is a node file named "*-INDEX" that is itself directly linked from
# the main index. Its own content is treated as a second-level index: any node
# slug mentioned inside it (word-bounded) counts as indexed-via-sub-index.
$subIndexes = @($allFiles | Where-Object {
    $_.Slug -match '-INDEX$' -and $directLinks.Contains("$($_.Type)/$($_.Slug)")
})
$subIndexContent = @{}
foreach ($si in $subIndexes) {
    $subIndexContent[$si.FullPath] = Get-Content $si.FullPath -Raw
}

# --- 4. Classify every node file ------------------------------------------------
$unindexed = New-Object System.Collections.Generic.List[object]
$viaSubIndex = New-Object System.Collections.Generic.List[object]

foreach ($f in $allFiles) {
    $key = "$($f.Type)/$($f.Slug)"
    if ($directLinks.Contains($key)) { continue }   # directly indexed

    $foundVia = $null
    foreach ($si in $subIndexes) {
        if ($si.FullPath -eq $f.FullPath) { continue }   # a sub-index doesn't index itself
        $content = $subIndexContent[$si.FullPath]
        $pattern = "(?<![\w-])" + [regex]::Escape($f.Slug) + "(?![\w-])"
        if ($content -match $pattern) { $foundVia = $si.RelPath; break }
    }

    if ($foundVia) {
        $viaSubIndex.Add([PSCustomObject]@{ File = $f.RelPath; Via = $foundVia })
    } else {
        $unindexed.Add($f)
    }
}

# --- 5. Inverse check: direct links pointing at files that don't exist ---------
$onDiskKeys = New-Object System.Collections.Generic.HashSet[string]
foreach ($f in $allFiles) { $onDiskKeys.Add("$($f.Type)/$($f.Slug)") | Out-Null }

$brokenLinks = New-Object System.Collections.Generic.List[string]
foreach ($key in $directLinks) {
    if (-not $onDiskKeys.Contains($key)) { $brokenLinks.Add($key) }
}

# --- 6. total_nodes frontmatter vs true disk count ------------------------------
$totalNodesMismatch = $null
if ($indexText -match 'total_nodes:\s*(\d+)') {
    $claimed = [int]$Matches[1]
    if ($claimed -ne $totalOnDisk) {
        $totalNodesMismatch = [PSCustomObject]@{ Claimed = $claimed; Actual = $totalOnDisk }
    }
} else {
    $totalNodesMismatch = [PSCustomObject]@{ Claimed = "(not found in frontmatter)"; Actual = $totalOnDisk }
}

# --- 7. Report -------------------------------------------------------------------
Write-Host "Node files on disk (decisions+context+insights+methods+lessons): $totalOnDisk"
Write-Host "Direct index links found in CONVERSATION_GRAPH_INDEX.md: $($directLinks.Count)"
Write-Host "Sub-index files recognised (*-INDEX.md, directly linked): $($subIndexes.Count)$(if ($subIndexes.Count -gt 0) { ' -> ' + (($subIndexes | ForEach-Object { $_.RelPath }) -join ', ') })"
Write-Host "Nodes indexed indirectly via a sub-index: $($viaSubIndex.Count)"
Write-Host ""

$fail = $false

if ($unindexed.Count -gt 0) {
    $fail = $true
    Write-Host "UNINDEXED FILES - on disk, no direct link, no sub-index coverage ($($unindexed.Count)):" -ForegroundColor Yellow
    if (-not $Quiet) {
        foreach ($f in ($unindexed | Sort-Object RelPath)) { Write-Host "  - $($f.RelPath)" }
    }
    Write-Host ""
}

if ($brokenLinks.Count -gt 0) {
    $fail = $true
    Write-Host "BROKEN INDEX LINKS - index points at a file that does not exist on disk ($($brokenLinks.Count)):" -ForegroundColor Yellow
    if (-not $Quiet) {
        foreach ($b in ($brokenLinks | Sort-Object)) { Write-Host "  - $b.md" }
    }
    Write-Host ""
}

if ($totalNodesMismatch) {
    $fail = $true
    Write-Host "TOTAL_NODES MISMATCH: frontmatter claims $($totalNodesMismatch.Claimed), disk actually holds $($totalNodesMismatch.Actual)" -ForegroundColor Yellow
    Write-Host ""
}

if ($fail) {
    Write-Host "############################################" -ForegroundColor Red
    Write-Host "# ⚠️  FAIL - INDEX/FILESYSTEM DRIFT DETECTED  ⚠️  #" -ForegroundColor Red
    Write-Host "############################################" -ForegroundColor Red
    exit 1
} else {
    Write-Host "############################################" -ForegroundColor Green
    Write-Host "# CLEAN - index and filesystem are in sync  #" -ForegroundColor Green
    Write-Host "############################################" -ForegroundColor Green
    Write-Host "Every node file is indexed (directly or via a linked sub-index)."
    Write-Host "Every direct index link resolves to a real file."
    Write-Host "total_nodes frontmatter matches the true on-disk file count ($totalOnDisk)."
    exit 0
}
