#requires -Version 5.1
param(
    [Parameter(Mandatory=$true)][string]$Target,
    [ValidateSet('academic-study','exam-preparation','mathematics','report-writing','presentation','office')][string]$Preset = 'report-writing',
    [switch]$IncludeSupporting,
    [switch]$Apply
)
$ErrorActionPreference = 'Stop'
$launcher = Join-Path $PSScriptRoot '..\use-skills.ps1'
$argsMap = @{ Preset = $Preset; Target = $Target; Agent = 'both' }
if ($IncludeSupporting) { $argsMap['IncludeSupporting'] = $true }
if (-not $Apply) { $argsMap['Preview'] = $true }
& $launcher @argsMap
