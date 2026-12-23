#requires -Version 5.1
param(
    [Parameter(Mandatory=$true)][string]$Target,
    [ValidateSet('continual-learning','research','literature-review','research-review','paper-writing','paper-reproduction')][string]$Preset = 'continual-learning',
    [switch]$IncludeSupporting,
    [switch]$Apply
)
$ErrorActionPreference = 'Stop'
$launcher = Join-Path $PSScriptRoot '..\use-skills.ps1'
$argsMap = @{ Preset = $Preset; Target = $Target; Agent = 'both' }
if ($IncludeSupporting) { $argsMap['IncludeSupporting'] = $true }
if (-not $Apply) { $argsMap['Preview'] = $true }
& $launcher @argsMap
