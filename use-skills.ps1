#requires -Version 5.1
<#
.SYNOPSIS
Launcher goc cho Personal AI Skills Library V5.1.1-Hardened.
.DESCRIPTION
- Chay khong tham so (hoac voi -Menu): mo menu tuong tac tieng Viet.
- Chay kem tham so CLI (-List, -Preset, -Skill, -Upgrade, -Preview, -Verify, -Backup, -Restore, -Rollback, -Recover, -Remove...):
  chuyen tiep nguyen ven sang tools\use-skills.ps1 voi duong dan tuong doi ($PSScriptRoot).
- Tu dong cai chinh sach ngon ngu (English internal + Vietnamese default responses) vao .agents\rules\language-policy.md, bang dieu tuyen theo nhu cau vao .agents\policies\skill-routing.md, va AGENTS.md gon nhe (khong ghi de AGENTS.md cua nguoi dung). Dung -SkipLanguagePolicy de bo qua.
- Ho tro Windows PowerShell 5.1+. Khong yeu cau Administrator. Khong cai global.
#>
[CmdletBinding(SupportsShouldProcess=$true, PositionalBinding=$false)]
param(
    [switch]$Menu,
    [string]$ManifestPath, [string]$SkillsRoot, [string]$PoliciesRoot,
    [switch]$List, [switch]$Detailed, [string]$Search, [string]$Info, [switch]$ListPresets,
    [Alias('Skills')][string[]]$Skill, [string]$Preset, [switch]$Upgrade,
    [switch]$IncludeSupporting, [switch]$IncludeOptional, [switch]$LegacyCompat,
    [string]$Target, [ValidateSet('codex','antigravity','both')][string]$Agent='both',
    [Alias('DryRun')][switch]$Preview, [switch]$Force, [switch]$Global,
    [string[]]$Remove, [switch]$Backup, [string]$Restore, [string]$Rollback,
    [switch]$Recover, [switch]$Verify, [switch]$AllowParentGitExclude, [switch]$AllowSharedGitExclude,
    [switch]$SkipGitExclude, [switch]$SkipLanguagePolicy,
    [Parameter(DontShow=$true)][ValidateRange(0,2147483647)][int]$TestSimulateFailureAfterSkill=0
)
$ErrorActionPreference = 'Stop'
if ($Global) { throw 'SECURITY: -Global is disabled. Only explicit project -Target installs are supported.' }

$enginePath = Join-Path $PSScriptRoot 'tools\use-skills.ps1'
$menuPath = Join-Path $PSScriptRoot 'tools\use-skills-menu.ps1'
if (-not $ManifestPath) { $ManifestPath = Join-Path $PSScriptRoot 'manifests\skills-manifest.json' }
if (-not $SkillsRoot) { $SkillsRoot = Join-Path $PSScriptRoot 'skills' }
if (-not $PoliciesRoot) { $PoliciesRoot = Join-Path $PSScriptRoot 'policies' }

if (-not [IO.File]::Exists($enginePath)) {
    throw "Khong tim thay cong cu cai dat: $enginePath"
}

if ($Menu -or $PSBoundParameters.Count -eq 0) {
    $unsupportedWithMenu = @($PSBoundParameters.Keys | Where-Object { $_ -notin @('Menu', 'ManifestPath', 'SkillsRoot', 'PoliciesRoot') })
    if ($unsupportedWithMenu.Count -gt 0) {
        throw ("Khong ho tro ket hop -Menu voi cac co CLI: -" + ($unsupportedWithMenu -join ', -') + '. Hay chay CLI truc tiep hoac chay -Menu rieng.')
    }
    if (-not [IO.File]::Exists($menuPath)) {
        throw "Khong tim thay menu tuong tac: $menuPath"
    }
    & $menuPath -EnginePath $enginePath -ManifestPath $ManifestPath -SkillsRoot $SkillsRoot
    exit $LASTEXITCODE
}

$forward = @{}
foreach ($kv in $PSBoundParameters.GetEnumerator()) {
    if ($kv.Key -eq 'Menu') { continue }
    $forward[$kv.Key] = $kv.Value
}
if (-not $forward.ContainsKey('ManifestPath')) { $forward['ManifestPath'] = $ManifestPath }
if (-not $forward.ContainsKey('SkillsRoot')) { $forward['SkillsRoot'] = $SkillsRoot }
if (-not $forward.ContainsKey('PoliciesRoot')) { $forward['PoliciesRoot'] = $PoliciesRoot }

& $enginePath @forward
exit $LASTEXITCODE
