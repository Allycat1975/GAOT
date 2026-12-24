# harvest.ps1 — Conversation Knowledge Graph Harvest Tool
# Reads Claude Code JSONL session files and outputs clean readable text
# for use as input to the conversation-harvester skill.
#
# Usage:
#   .\harvest.ps1 -SessionPath <path-to-session.jsonl> [-OutputPath <output.txt>]
#   .\harvest.ps1 -ProjectPath <project-dir> [-MinLines 100]
#
# Examples:
#   .\harvest.ps1 -SessionPath "C:\Users\Laurien\.claude\projects\c--Users-Laurien-Downloads-genesis-holdings\81f297ac-5a55-4d8e-b764-76bd803723db.jsonl"
#   .\harvest.ps1 -ProjectPath "C:\Users\Laurien\.claude\projects\c--Users-Laurien-Downloads-genesis-holdings" -MinLines 200

param(
    [string]$SessionPath,        # Path to a single JSONL session file
    [string]$ProjectPath,        # Path to a project folder (lists all sessions)
    [string]$OutputPath,         # Optional: write output to file instead of stdout
    [int]$MinLines = 0,          # Only list sessions with at least N lines (for ProjectPath mode)
    [int]$MaxTurnLength = 800,   # Truncate individual turns at this character count
    [switch]$ListOnly            # Only list sessions, don't extract text
)

function Extract-Session {
    param([string]$FilePath)

    $lines = Get-Content $FilePath -ErrorAction SilentlyContinue
    if (-not $lines) { return }

    $output = @()
    $output += "# SESSION: $(Split-Path $FilePath -Leaf)"
    $output += "# Lines: $($lines.Count)"
    $output += "# ---"
    $output += ""

    foreach ($line in $lines) {
        try {
            $obj = $line | ConvertFrom-Json -ErrorAction SilentlyContinue
            if ($null -eq $obj) { continue }

            if ($obj.type -eq 'user' -or $obj.type -eq 'assistant') {
                $role = $obj.message.role
                $content = $obj.message.content
                $text = ''

                if ($content -is [array]) {
                    $text = ($content | Where-Object { $_.type -eq 'text' } | ForEach-Object { $_.text }) -join ' '
                } elseif ($content -is [string]) {
                    $text = $content
                }

                # Skip empty, very short, or system/tool messages
                $text = $text.Trim()
                if ($text.Length -lt 80) { continue }

                # Skip context summaries from session continuations
                if ($text -match '^This session is being continued from') { continue }

                # Skip IDE-opened file notifications (not conversational content)
                if ($text -match '^\s*<ide_opened_file>') {
                    $text = $text -replace '<ide_opened_file>.*?</ide_opened_file>', ''
                    $text = $text.Trim()
                    if ($text.Length -lt 80) { continue }
                }

                # Truncate long turns
                if ($text.Length -gt $MaxTurnLength) {
                    $text = $text.Substring(0, $MaxTurnLength) + "...[truncated]"
                }

                $roleLabel = if ($role -eq 'user') { 'GUARDIAN' } else { 'CLAUDE' }
                $output += "[$roleLabel]: $text"
                $output += ""
            }
        } catch { continue }
    }

    return $output
}

# ---- MODE 1: List all sessions in a project folder ----
if ($ProjectPath) {
    $files = Get-ChildItem $ProjectPath -Filter "*.jsonl" | Sort-Object Length -Descending

    Write-Host ""
    Write-Host "Sessions in: $ProjectPath"
    Write-Host "Total: $($files.Count) sessions"
    Write-Host ""
    Write-Host ("UUID".PadRight(40) + "Lines".PadRight(8) + "Size")
    Write-Host ("-" * 70)

    foreach ($f in $files) {
        $lineCount = (Get-Content $f.FullName | Measure-Object -Line).Lines
        if ($lineCount -ge $MinLines) {
            $uuid = $f.BaseName.Substring(0, [Math]::Min(36, $f.BaseName.Length))
            Write-Host ("$uuid".PadRight(40) + "$lineCount".PadRight(8) + "$([Math]::Round($f.Length/1024))KB")
        }
    }

    if (-not $ListOnly) {
        Write-Host ""
        Write-Host "Run again with -SessionPath <uuid>.jsonl to extract a specific session."
    }
    return
}

# ---- MODE 2: Extract a single session ----
if ($SessionPath) {
    if (-not (Test-Path $SessionPath)) {
        Write-Error "Session file not found: $SessionPath"
        return
    }

    $extracted = Extract-Session -FilePath $SessionPath

    if ($OutputPath) {
        $extracted | Out-File $OutputPath -Encoding utf8
        Write-Host "Extracted to: $OutputPath"
        Write-Host "Lines: $($extracted.Count)"
    } else {
        $extracted | ForEach-Object { Write-Output $_ }
    }
    return
}

# ---- No mode selected ----
Write-Host "Usage:"
Write-Host "  List all sessions in a project:"
Write-Host "    .\harvest.ps1 -ProjectPath 'C:\Users\Laurien\.claude\projects\c--Users-Laurien-Downloads-genesis-holdings'"
Write-Host ""
Write-Host "  Extract a session:"
Write-Host "    .\harvest.ps1 -SessionPath 'C:\Users\Laurien\.claude\projects\c--Users-Laurien-Downloads-genesis-holdings\SESSION_UUID.jsonl'"
Write-Host ""
Write-Host "  Extract and save:"
Write-Host "    .\harvest.ps1 -SessionPath '...\SESSION_UUID.jsonl' -OutputPath harvest_output.txt"
Write-Host ""
Write-Host "  List sessions with >200 lines:"
Write-Host "    .\harvest.ps1 -ProjectPath '...\genesis-holdings' -MinLines 200"
