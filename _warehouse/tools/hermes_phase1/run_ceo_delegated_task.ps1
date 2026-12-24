param(
    [Parameter(Mandatory = $true)]
    [string]$Title,

    [Parameter(Mandatory = $true)]
    [string]$Packet,

    [Parameter(Mandatory = $true)]
    [string]$Out
)

python "$PSScriptRoot\ceo_delegated_task.py" --title $Title --packet $Packet --out $Out
