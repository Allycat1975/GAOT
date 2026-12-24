[CmdletBinding()]
param()

$ErrorActionPreference = 'Continue'
$root = 'C:\Users\Laurien\Downloads\MYCI COMPANY'
$ollama = 'C:\Users\Laurien\AppData\Local\Programs\Ollama\ollama.exe'
$log = Join-Path $root '.openmono-workers\session-start.log'
New-Item -ItemType Directory -Force -Path (Split-Path -Parent $log) | Out-Null

function Write-SessionLog([string]$Message) {
    Add-Content -LiteralPath $log -Value ("{0} {1}" -f (Get-Date -Format o), $Message)
}

try {
    $listening = @(netstat -ano | Select-String ':11435\s+.*LISTENING')
    if ($listening.Count -eq 0 -and (Test-Path -LiteralPath $ollama)) {
        Get-Process -Name ollama -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
        Start-Sleep -Seconds 1
        Write-SessionLog 'Starting Ollama on 172.17.32.1:11435.'
        $psi = New-Object System.Diagnostics.ProcessStartInfo
        $psi.FileName = $ollama
        $psi.Arguments = 'serve'
        $psi.UseShellExecute = $false
        $psi.CreateNoWindow = $true
        $psi.EnvironmentVariables['OLLAMA_HOST'] = '172.17.32.1:11435'
        [System.Diagnostics.Process]::Start($psi) | Out-Null
        Start-Sleep -Seconds 3
    }

    # This process intentionally stays alive. WSL otherwise shuts down when
    # the last command exits, which takes Docker and the ACP port with it.
    Write-SessionLog 'Starting persistent WSL/OpenMono runtime.'
    $bash = "bash '/mnt/c/Users/Laurien/Downloads/MYCI COMPANY/scripts/start-genesis-openmono.sh'; exec tail -f /dev/null"
    & wsl.exe -d Ubuntu -- bash -lc $bash *>> $log
}
catch {
    Write-SessionLog ("Startup error: " + $_.Exception.Message)
    exit 1
}
