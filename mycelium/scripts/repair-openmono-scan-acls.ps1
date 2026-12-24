[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$principal = 'ALASTAIR-PC\Laurien:(OI)(CI)RX'
$targets = @(
    'C:\Users\Laurien\Downloads\genesis_holdings\.pytest_cache',
    'C:\Users\Laurien\Downloads\genesis_holdings\aria_sino\supplier_attestation_service\.pytest_cache',
    'C:\Users\Laurien\Downloads\genesis_holdings\genie\.pytest_cache',
    'C:\Users\Laurien\Downloads\genesis_holdings\genie\.local-pytest-tmp\agent-setup-genie',
    'C:\Users\Laurien\Downloads\genesis_holdings\genie\.local-pytest-tmp\current-full',
    'C:\Users\Laurien\Downloads\genesis_holdings\genie\.local-pytest-tmp\fresh-20260907-1924',
    'C:\Users\Laurien\Downloads\genesis_holdings\.tmp\full-test-20260909-112244\genie',
    'C:\Users\Laurien\Downloads\genesis_holdings\.tmp\full-test-20260911-083103\genie',
    'C:\Users\Laurien\Downloads\genesis_holdings\.tmp\full-test-20260911-090128\genie',
    'C:\Users\Laurien\Downloads\genesis_holdings\.tmp\full-test-20260911-090452\genie',
    'C:\Users\Laurien\Downloads\genesis_holdings\.tmp\full-test-20260911-095006\genie',
    'C:\Users\Laurien\Downloads\genesis_holdings\.tmp\full-test-20260911-095330\genie',
    'C:\Users\Laurien\Downloads\genesis_holdings\.tmp\full-test-20260911-100503\genie',
    'C:\Users\Laurien\Downloads\genesis_holdings\.tmp\full-test-20260911-100845\genie'
)

foreach ($target in $targets) {
    if (-not (Test-Path -LiteralPath $target)) { continue }
    & takeown.exe /F $target /R /D Y | Out-Null
    & icacls.exe $target /grant $principal /T /C | Out-Null
}
