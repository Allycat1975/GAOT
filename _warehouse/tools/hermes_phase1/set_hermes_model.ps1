param(
    [string]$Model = "deepseek-v4.1-flash",
    [switch]$Persist
)

$env:HERMES_MODEL = $Model

if ($Persist) {
    [Environment]::SetEnvironmentVariable("HERMES_MODEL", $Model, "User")
    Write-Host "Persisted HERMES_MODEL for the current user: $Model"
} else {
    Write-Host "Set HERMES_MODEL for this PowerShell session: $Model"
}

Write-Host "Active HERMES_MODEL: $env:HERMES_MODEL"
