[CmdletBinding()]
param(
    [string]$Workspace = (Get-Location).Path,
    [int[]]$AcpPorts = @(7476,7477,7478),
    [string[]]$OllamaUris = @('http://127.0.0.1:11434','http://172.17.32.1:11435')
)

$ErrorActionPreference = 'Stop'
$results = New-Object System.Collections.Generic.List[object]
function Result([string]$Check, [string]$Status, [string]$Detail) {
    $results.Add([pscustomobject]@{ Check=$Check; Status=$Status; Detail=$Detail })
}
function NativeText([object[]]$Value) { return ((@($Value) | ForEach-Object { [string]$_ }) -join "`n") -replace "`0", '' }
function TcpOpen([string]$HostName, [int]$Port) {
    $client = New-Object System.Net.Sockets.TcpClient
    try { $task=$client.ConnectAsync($HostName,$Port); if(-not $task.Wait(2000)){return $false}; return $client.Connected }
    catch { return $false } finally { $client.Dispose() }
}
function HttpCode([string]$Uri) {
    try {
        $request=[System.Net.HttpWebRequest]::Create($Uri); $request.Method='GET'; $request.Timeout=3000
        $response=[System.Net.HttpWebResponse]$request.GetResponse(); try { return [int]$response.StatusCode } finally {$response.Dispose()}
    } catch [System.Net.WebException] {
        if ($_.Exception.Response) { try { return [int]([System.Net.HttpWebResponse]$_.Exception.Response).StatusCode } catch { return -1 } }
        return -1
    } catch { return -1 }
}
function SafeValue([object]$Value, [string]$Key='') {
    if ($null -eq $Value) { return '<null>' }
    if ($Key -match '(?i)(key|token|secret|password|credential|authorization|cookie)') { return '<redacted>' }
    return ([string]$Value -replace '(?i)([?&](?:api[-_]?key|token|secret|password|access_token)=)[^&\s]+','$1<redacted>' -replace '(?i)(bearer\s+|basic\s+)[^\s]+','$1<redacted>')
}
function SettingLeaves([object]$Node,[string]$Path='') {
    if ($Node -is [pscustomobject]) {
        foreach ($p in $Node.PSObject.Properties) { foreach($x in (SettingLeaves $p.Value $(if($Path){'{0}.{1}' -f $Path,$p.Name}else{$p.Name}))){$x} }
    } elseif ($Path) { [pscustomobject]@{Path=$Path;Value=$Node} }
}
function Remove-JsoncComments([string]$Text) {
    $builder = New-Object Text.StringBuilder
    $inString = $false; $escaped = $false; $lineComment = $false; $blockComment = $false
    for ($i=0; $i -lt $Text.Length; $i++) {
        $ch = $Text[$i]
        if ($lineComment) {
            if ($ch -eq "`r" -or $ch -eq "`n") { $lineComment = $false; [void]$builder.Append($ch) } else { [void]$builder.Append(' ') }
            continue
        }
        if ($blockComment) {
            if ($ch -eq '*' -and $i + 1 -lt $Text.Length -and $Text[$i+1] -eq '/') { $blockComment = $false; $i++; [void]$builder.Append('  ') }
            elseif ($ch -eq "`r" -or $ch -eq "`n") { [void]$builder.Append($ch) } else { [void]$builder.Append(' ') }
            continue
        }
        if ($inString) {
            [void]$builder.Append($ch)
            if ($escaped) { $escaped = $false }
            elseif ($ch -eq '\\') { $escaped = $true }
            elseif ($ch -eq '"') { $inString = $false }
            continue
        }
        if ($ch -eq '"') { $inString = $true; [void]$builder.Append($ch); continue }
        if ($ch -eq '/' -and $i + 1 -lt $Text.Length -and $Text[$i+1] -eq '/') { $lineComment = $true; $i++; [void]$builder.Append('  '); continue }
        if ($ch -eq '/' -and $i + 1 -lt $Text.Length -and $Text[$i+1] -eq '*') { $blockComment = $true; $i++; [void]$builder.Append('  '); continue }
        [void]$builder.Append($ch)
    }
    return $builder.ToString()
}
function Read-Jsonc([string]$Path) {
    $raw = Get-Content -LiteralPath $Path -Raw
    # VS Code JSONC permits comments and trailing commas; preserve strings while removing comments.
    $clean = Remove-JsoncComments $raw
    $clean = $clean -replace '(?m),\s*([}\]])', '$1'
    return $clean | ConvertFrom-Json
}

Result 'Workspace' $(if(Test-Path -LiteralPath $Workspace -PathType Container){'PASS'}else{'FAIL'}) $(if(Test-Path -LiteralPath $Workspace -PathType Container){(Resolve-Path -LiteralPath $Workspace).Path}else{'Directory does not exist.'})
try {
    $wsl=NativeText (& wsl.exe -l -v 2>&1)
    if($LASTEXITCODE -ne 0 -or -not $wsl){Result 'WSL' 'FAIL' 'wsl.exe could not enumerate distributions.'}
    elseif($wsl -match '(?im)Ubuntu[^\r\n]*Running[^\r\n]*2'){Result 'WSL' 'PASS' 'Ubuntu is running (WSL 2).'}
    elseif($wsl -match '(?im)Ubuntu[^\r\n]*Stopped'){Result 'WSL' 'FAIL' 'Ubuntu is installed but stopped.'}
    else {Result 'WSL' 'WARN' 'WSL responded, but running Ubuntu was not detected.'}
} catch {Result 'WSL' 'FAIL' 'wsl.exe unavailable or access denied.'}

$docker=Get-Command docker -ErrorAction SilentlyContinue
if(-not $docker){
    try {
        $version=NativeText (& wsl.exe -d Ubuntu -- bash -lc 'docker info --format "{{.ServerVersion}}"' 2>&1)
        if($LASTEXITCODE -eq 0 -and $version){Result 'Docker' 'PASS' ('Docker Engine {0} is reachable through WSL.' -f $version)}else{Result 'Docker' 'FAIL' 'Docker CLI is absent on Windows and WSL Docker is not reachable.'}
    } catch {Result 'Docker' 'FAIL' 'Docker CLI is absent on Windows and WSL Docker is not reachable.'}
}
else {try{$version=NativeText (& docker info --format '{{.ServerVersion}}' 2>&1);if($LASTEXITCODE -eq 0 -and $version){Result 'Docker' 'PASS' ('Docker Engine {0} is reachable.' -f $version)}else{Result 'Docker' 'FAIL' 'Docker Engine is not reachable.'}}catch{Result 'Docker' 'FAIL' 'Docker check failed.'}}

$worker=$false
foreach($base in $OllamaUris){$code=HttpCode ('{0}/api/tags' -f $base.TrimEnd('/'));if($code -ge 200 -and $code -lt 300){Result ('Ollama {0}' -f $base) 'PASS' ('HTTP {0}; body omitted.' -f $code);$worker=$true}else{Result ('Ollama {0}' -f $base) 'FAIL' ('Endpoint returned HTTP {0} or is unreachable.' -f $code)}}
if(-not $worker){Result 'Ollama worker' 'FAIL' 'No configured Ollama/DeepSeek endpoint responded.'}

foreach($port in $AcpPorts){if(TcpOpen '127.0.0.1' $port){$code=HttpCode ('http://127.0.0.1:{0}/' -f $port);Result ('ACP {0}' -f $port) 'PASS' ('TCP listener reachable; HTTP probe {0}; body omitted.' -f $code)}else{Result ('ACP {0}' -f $port) 'FAIL' 'No listener reachable on 127.0.0.1.'}}

$settingFiles=@((Join-Path $Workspace '.vscode\settings.json'),(Join-Path $env:APPDATA 'Code\User\settings.json'),(Join-Path $env:APPDATA 'Code - Insiders\User\settings.json'))|Select-Object -Unique
$found=$false
foreach($file in $settingFiles){if(-not(Test-Path -LiteralPath $file -PathType Leaf)){continue};$found=$true;try{$json=Read-Jsonc $file;$matches=@(SettingLeaves $json|Where-Object{$_.Path -match '(?i)(openmono|acp|ollama|deepseek|model)'});if($matches.Count){$summary=($matches|ForEach-Object{SafeValue $_.Value $_.Path})-join '; ';Result ('VS Code settings: {0}' -f $file) 'PASS' $summary}else{Result ('VS Code settings: {0}' -f $file) 'WARN' 'No OpenMono/ACP/worker keys found.'}}catch{Result ('VS Code settings: {0}' -f $file) 'WARN' 'Settings file is not valid JSON/JSONC.'}}
if(-not $found){Result 'VS Code settings' 'WARN' 'No workspace or user settings file found.'}

$odir=Join-Path $Workspace '.openmono';if(-not(Test-Path -LiteralPath $odir -PathType Container)){Result 'Workspace lock' 'WARN' '.openmono directory is absent.'}else{$locks=@(Get-ChildItem -LiteralPath $odir -Recurse -Force -File -ErrorAction SilentlyContinue|Where-Object{$_.Name -match '(?i)(lock|acp)'});if($locks.Count){Result 'Workspace lock' 'PASS' 'Runtime lock/ACP file found (path omitted).'}else{Result 'Workspace lock' 'WARN' '.openmono exists, but no lock/ACP file is present.'}}

Write-Output ''
$results|Format-Table -AutoSize|Out-String|Write-Output
$failed=@($results|Where-Object Status -eq 'FAIL').Count;$warned=@($results|Where-Object Status -eq 'WARN').Count
Write-Output ('Summary: {0} failure(s), {1} warning(s).' -f $failed,$warned)
if($failed){exit 1}else{exit 0}
