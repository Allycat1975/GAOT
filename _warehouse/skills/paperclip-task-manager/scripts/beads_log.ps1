# beads_log.ps1 — Genesis Holdings Bead Logger
# Usage: see SKILL.md for full examples
# Version: 1.0 | 2026-05-16

param(
    [Parameter(Mandatory=$true)]
    [ValidateSet("MICRO","PROJECT","COMPANY","GROUP","HOLDING")]
    [string]$Level,

    [Parameter(Mandatory=$true)]
    [string]$Node,

    [Parameter(Mandatory=$false)]
    [string]$Avatar = "",

    [Parameter(Mandatory=$false)]
    [string]$PaperclipIssueId = "",

    [Parameter(Mandatory=$false)]
    [string]$PaperclipRunId = "",

    [Parameter(Mandatory=$false)]
    [ValidateSet("critical","high","normal")]
    [string]$Priority = "normal",

    [Parameter(Mandatory=$false)]
    [string]$Tags = "",

    [Parameter(Mandatory=$true)]
    [string]$Content,

    [Parameter(Mandatory=$false)]
    [string]$BeadsRoot = "C:\Users\Laurien\Downloads\genesis_holdings\_beads"
)

# Generate a UUID
$id = [System.Guid]::NewGuid().ToString()

# ISO 8601 timestamp
$timestamp = (Get-Date).ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ssZ")

# Construct filename: YYYY-MM-DD_LEVEL_NODE_shortid.md
$shortId = $id.Substring(0, 8)
$datePrefix = (Get-Date).ToString("yyyy-MM-dd")
$safeNode = $Node -replace '[^a-zA-Z0-9_-]', '_'
$filename = "${datePrefix}_${Level}_${safeNode}_${shortId}.md"

# Determine target directory
$targetDir = $BeadsRoot
if (-not (Test-Path $targetDir)) {
    New-Item -ItemType Directory -Force -Path $targetDir | Out-Null
}

$filePath = Join-Path $targetDir $filename

# Append avatar tag to tags if provided
$resolvedTags = $Tags
if ($Avatar) {
    $avatarTag = "avatar:$Avatar"
    $resolvedTags = if ($Tags) { "$Tags,$avatarTag" } else { $avatarTag }
}

# Build the Bead content
$beadContent = @"
---
id: $id
level: $Level
node: $Node
avatar: $Avatar
paperclip_issue_id: $PaperclipIssueId
paperclip_run_id: $PaperclipRunId
timestamp: $timestamp
priority: $Priority
tags: $resolvedTags
---

$Content
"@

# Write the Bead
Set-Content -Path $filePath -Value $beadContent -Encoding utf8

Write-Host "Bead logged: $filePath"
Write-Host "  ID: $id"
Write-Host "  Level: $Level | Node: $Node | Priority: $Priority"
if ($Avatar) { Write-Host "  Avatar: $Avatar" }
if ($PaperclipIssueId) {
    Write-Host "  Paperclip issue: $PaperclipIssueId"
} else {
    Write-Host "  Paperclip issue: (none - manual session)"
}
