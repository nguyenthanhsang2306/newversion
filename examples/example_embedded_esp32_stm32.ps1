#requires -Version 5.1
param(
    [Parameter(Mandatory=$true)][string]$Target,
    [ValidateSet('esp32','stm32','edge-ai')][string]$Platform = 'esp32',
    [switch]$IncludeSupporting,
    [switch]$Apply
)
$ErrorActionPreference = 'Stop'
$launcher = Join-Path $PSScriptRoot '..\use-skills.ps1'
$argsMap = @{ Preset = $Platform; Target = $Target; Agent = 'both' }
if ($IncludeSupporting) { $argsMap['IncludeSupporting'] = $true }
if (-not $Apply) { $argsMap['Preview'] = $true }
& $launcher @argsMap
