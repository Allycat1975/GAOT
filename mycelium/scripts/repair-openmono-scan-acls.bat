@echo off
setlocal
for %%D in (
  "C:\Users\Laurien\Downloads\genesis_holdings\aria_sino\supplier_attestation_service\.pytest_cache"
  "C:\Users\Laurien\Downloads\genesis_holdings\genie\.local-pytest-tmp\agent-setup-genie"
  "C:\Users\Laurien\Downloads\genesis_holdings\genie\.local-pytest-tmp\current-full"
  "C:\Users\Laurien\Downloads\genesis_holdings\genie\.local-pytest-tmp\fresh-20260907-1924"
  "C:\Users\Laurien\Downloads\genesis_holdings\.tmp\full-test-20260909-112244\genie"
  "C:\Users\Laurien\Downloads\genesis_holdings\.tmp\full-test-20260911-083103\genie"
  "C:\Users\Laurien\Downloads\genesis_holdings\.tmp\full-test-20260911-090128\genie"
  "C:\Users\Laurien\Downloads\genesis_holdings\.tmp\full-test-20260911-090452\genie"
  "C:\Users\Laurien\Downloads\genesis_holdings\.tmp\full-test-20260911-095006\genie"
  "C:\Users\Laurien\Downloads\genesis_holdings\.tmp\full-test-20260911-095330\genie"
  "C:\Users\Laurien\Downloads\genesis_holdings\.tmp\full-test-20260911-100503\genie"
  "C:\Users\Laurien\Downloads\genesis_holdings\.tmp\full-test-20260911-100845\genie"
) do (
  if exist "%%~D" (
    takeown.exe /F "%%~D" /R /D Y >nul
    icacls.exe "%%~D" /grant "ALASTAIR-PC\Laurien:(OI)(CI)RX" /T /C >nul
  )
)
