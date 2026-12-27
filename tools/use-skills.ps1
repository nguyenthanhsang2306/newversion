#requires -Version 5.1
<#
.SYNOPSIS
Install V5 skills into one project. Both agents share .agents/skills.
.DESCRIPTION
Use -List, -ListPresets or -Info NAME (Python 3 and PyYAML for YAML).
-Preset NAME installs primary and required safety tiers. Add -IncludeSupporting
or -IncludeOptional independently. -LegacyCompat selects V4.1 membership.
Use -Preview before mutations. Backups and journals remain in .agents-tx.
Linked worktrees skip shared info/exclude unless -AllowSharedGitExclude is
specified. A target below the repository root also needs -AllowParentGitExclude.
-Restore takes a snapshot directory printed by -Backup. -Recover undoes
an interrupted transaction. -Rollback takes a committed transaction ID.
#>
[CmdletBinding(SupportsShouldProcess=$true, PositionalBinding=$false)]
param(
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
# Invocations such as -Verify, -Remove and SKIP may run no native commands.
$global:LASTEXITCODE = 0
if ($Global) { throw 'SECURITY: -Global is disabled. Only explicit project -Target installs are supported.' }
if (-not $ManifestPath) { $ManifestPath = Join-Path $PSScriptRoot '../manifests/skills-manifest.json' }
if (-not $SkillsRoot) { $SkillsRoot = Join-Path $PSScriptRoot '../skills' }
if (-not $PoliciesRoot) { $PoliciesRoot = Join-Path $PSScriptRoot '../policies' }
$dry = $Preview -or $WhatIfPreference
$utf8 = [Text.UTF8Encoding]::new($false)
$sep = [IO.Path]::DirectorySeparatorChar
$comparison = [StringComparison]::OrdinalIgnoreCase
if ($sep -eq '/') { $comparison = [StringComparison]::Ordinal }

function Assert-Name([string]$Name) {
    if ($Name -cnotmatch '\A[A-Za-z0-9][A-Za-z0-9-]{0,62}\z' -or
        $Name -match '^(con|prn|aux|nul|com[0-9]|lpt[0-9])$') { throw "Unsafe name: '$Name'" }
}

function Assert-Physical([string]$Path) {
    # Probe ancestors individually before descending, including dangling links.
    $root = [IO.Path]::GetPathRoot($Path)
    if (-not $root -or -not [IO.Directory]::Exists($root)) { throw "Invalid filesystem root: $Path" }
    $part = $root
    foreach ($piece in @('') + $Path.Substring($root.Length).Split($sep)) {
        if ($piece) { $part = [IO.Path]::Combine($part,$piece) }
        try { $attr = [IO.File]::GetAttributes($part) }
        catch [IO.FileNotFoundException] { break }
        catch [IO.DirectoryNotFoundException] { break }
        if ($attr -band [IO.FileAttributes]::ReparsePoint) { throw "ReparsePoint (symlink/junction) refused: $part" }
        if ($part -ne $Path -and -not ($attr -band [IO.FileAttributes]::Directory)) {
            throw "Expected directory: $part"
        }
    }
}

function Get-PhysicalPath([string]$Value) {
    if ([string]::IsNullOrWhiteSpace($Value) -or $Value -match '[\r\n]') { throw 'Invalid or empty path' }
    $path = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Value)
    $path = [IO.Path]::GetFullPath($path)
    if ($path.Length -gt [IO.Path]::GetPathRoot($path).Length) { $path = $path.TrimEnd($sep) }
    Assert-Physical $path
    return $path
}

function Test-Within($Child,$Parent) {
    return $Child.Equals($Parent,$comparison) -or $Child.StartsWith(($Parent.TrimEnd($sep)+$sep),$comparison)
}

function Get-ChildrenSafe($Dir) {
    $names = @{}
    foreach ($entry in Get-ChildItem -LiteralPath $Dir -Force) {
        if ($entry.Attributes -band [IO.FileAttributes]::ReparsePoint) {
            throw "ReparsePoint refused: $($entry.FullName)"
        }
        if ($names.ContainsKey($entry.Name)) { throw "Case collision: $($entry.FullName)" }
        $names[$entry.Name] = $true
        $entry
    }
}

function Get-TreeFiles($Dir) {
    foreach ($entry in Get-ChildrenSafe $Dir) {
        if ($entry.PSIsContainer) { Get-TreeFiles $entry.FullName }
        else { $entry }
    }
}

function Get-BytesHash([byte[]]$Bytes) {
    $sha = [Security.Cryptography.SHA256]::Create()
    try { return [BitConverter]::ToString($sha.ComputeHash($Bytes)).Replace('-','').ToLowerInvariant() }
    finally { $sha.Dispose() }
}

# Windows PowerShell 5.1 can suppress Get-FileHash internals under -File -WhatIf.
function Get-FileHashDirect([string]$FilePath) {
    $stream = [IO.File]::OpenRead($FilePath)
    try {
        $sha = [Security.Cryptography.SHA256]::Create()
        try { return [BitConverter]::ToString($sha.ComputeHash($stream)).Replace('-','').ToLowerInvariant() }
        finally { $sha.Dispose() }
    }
    finally { $stream.Dispose() }
}

function Get-PathHash($Path) {
    Assert-Physical $Path
    if ([IO.File]::Exists($Path)) {
        return Get-FileHashDirect $Path
    }
    if (-not [IO.Directory]::Exists($Path)) { return $null }
    # Match third_party_audit.json and m3_build_candidate_manifest.py: sorted relative POSIX path:sha256, LF.
    $digests = @{}
    foreach ($file in Get-TreeFiles $Path) {
        $key = $file.FullName.Substring($Path.Length+1).Replace('\','/')
        $digests[$key] = Get-FileHashDirect $file.FullName
    }
    [string[]]$keys = @($digests.Keys)
    [Array]::Sort($keys,[StringComparer]::Ordinal)
    $builder = [Text.StringBuilder]::new()
    foreach ($key in $keys) { [void]$builder.Append($key).Append(':').Append($digests[$key]).Append([char]10) }
    return Get-BytesHash $utf8.GetBytes($builder.ToString())
}

function Assert-DirectoryHashParity($SourceDir,$StageDir,$Expected) {
    if ((Get-PathHash $SourceDir) -ne $Expected -or (Get-PathHash $StageDir) -ne $Expected) {
        throw "SHA-256 staging mismatch: $SourceDir -> $StageDir"
    }
}

function Read-JsonFile($Path) {
    Assert-Physical $Path
    return ([IO.File]::ReadAllText($Path,$utf8) | ConvertFrom-Json)
}

function Get-Frontmatter($Name) {
    $path = Join-Path $SkillsRoot "$Name/SKILL.md"
    Assert-Physical $path
    $python = Get-Command python -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    if (-not $python) { throw 'Full frontmatter parsing requires Python 3 and PyYAML.' }
    $code = @"
import json, pathlib, sys
try:
    import yaml
except ModuleNotFoundError as exc:
    if exc.name != 'yaml':
        raise
    sys.exit(2)
lines = pathlib.Path(sys.argv[1]).read_text(encoding='utf-8-sig').splitlines(True)
if not lines or lines[0].rstrip() != '---':
    raise ValueError('Missing YAML frontmatter')
end = next(i for i,line in enumerate(lines[1:],1) if line.rstrip() in ('---','...'))
data = yaml.safe_load(''.join(lines[1:end]))
if not isinstance(data,dict) or not data.get('description'):
    raise ValueError('Invalid skill frontmatter')
print(json.dumps(data, ensure_ascii=True, default=str))
"@
    $json = & $python.Source -I -B -c $code $path
    if ($LASTEXITCODE -eq 2) { throw 'PyYAML is required in the active Python environment. Isolated mode (-I) excludes --user packages.' }
    if ($LASTEXITCODE -ne 0) { throw "Cannot parse $path. Check Python 3, PyYAML and YAML syntax." }
    $data = $json | ConvertFrom-Json
    if ($data.name -cne $Name) { throw "Frontmatter name mismatch: $path" }
    return $data
}

$catalog = @{}
$routes = @{}
$legacy = @{}
$tiers = 'primary','required_safety_deps','supporting','optional'
$visited = @{}

function Get-SkillName([string]$Name) {
    if (-not $catalog.ContainsKey($Name)) { throw "Unknown skill reference: '$Name'" }
    return $catalog[$Name].skill_name
}

function Test-Dependencies([string]$Name) {
    $Name = Get-SkillName $Name
    if ($visited[$Name] -eq 'active') { throw "Dependency cycle at $Name" }
    if ($visited[$Name]) { return }
    $visited[$Name] = 'active'
    foreach ($dep in $catalog[$Name].dependencies) { Test-Dependencies $dep }
    $visited[$Name] = 'done'
}

function Import-Catalog($Data) {
    if (-not $Data.skills -or $Data.presets -isnot [array]) { throw 'Expected a V5 manifest with skills[] and presets[].' }
    foreach ($s in $Data.skills) {
        $n = $s.skill_name
        Assert-Name $n
        if ($catalog.ContainsKey($n)) { throw "Duplicate or case collision: $n" }
        if (-not $s.checksum -or $s.checksum -cnotmatch '\A[a-f0-9]{64}\z') { throw "Missing or unpinned manifest checksum: $n" }
        $catalog[$n] = $s
    }
    foreach ($n in $catalog.Keys) { Test-Dependencies $n }
    foreach ($p in $Data.presets) {
        # Each alias points directly to a canonical object. No chains or shadowing.
        foreach ($key in @($p.canonical_id) + @($p.aliases)) {
            Assert-Name $key
            if ($routes.ContainsKey($key)) { throw "Preset/alias cycle or case collision: $key" }
            $routes[$key] = $p
        }
        foreach ($tier in $tiers) {
            if ($p.tiers.$tier -isnot [array]) { throw "Invalid tier $tier in $($p.canonical_id)" }
            foreach ($ref in $p.tiers.$tier) { [void](Get-SkillName $ref) }
        }
    }
    foreach ($prop in $Data.legacy_v4_1_presets.PSObject.Properties) {
        $key = $prop.Name
        $entry = $prop.Value
        Assert-Name $key
        if ($entry.resolved_to -isnot [array]) { throw "Invalid legacy preset: $key" }
        foreach ($ref in $entry.resolved_to) { [void](Get-SkillName $ref) }
        $id = $entry.canonical_preset
        if ($id -and ($routes[$id].canonical_id -ne $id -or
            ($routes[$key] -and $routes[$key].canonical_id -ne $id))) {
            throw "Unknown canonical preset, alias cycle or collision: $key -> $id"
        }
        if ($routes[$key] -and (@($routes[$key].canonical_id) + $routes[$key].aliases) -cnotcontains $key) {
            throw "Legacy preset case collision: $key"
        }
        $legacy[$key] = $entry
    }
}

$selected = [ordered]@{}
$script:retiredSkills = @('android-adb-device-ops')
$script:ledgerRequiredSafetyDeps = @()
$script:activeRequiredSafetyDeps = @()
$script:ledgerLegacyCompat = $false
$script:ledgerPresetApplied = $null
$script:managedInstructions = @{}
$script:stagedBlobs = @{}
$script:policyVersion = '1.0.0'
function Add-Selection($Ref,$Tier) {
    $n = Get-SkillName $Ref
    if (-not $selected.Contains($n)) { $selected[$n] = $Tier }
}

function Resolve-Selection {
    $script:activeRequiredSafetyDeps = @($script:ledgerRequiredSafetyDeps)
    if ($Upgrade -and -not $Preset -and -not $Skill) {
        if (-not $owners.Count) { throw 'No managed skills found to upgrade. Install with -Preset or -Skill first.' }
        foreach ($n in ($owners.Keys | Sort-Object)) {
            if ($script:retiredSkills -contains $n) {
                Write-Warning "MIGRATION [RETIRED]: '$n' was retired after V5.1; preserving local files and ledger entry without reinstalling. Run -Remove $n if you wish to remove it."
                continue
            }
            if (-not $catalog.ContainsKey($n)) {
                throw "Unknown skill reference in ledger: '$n'"
            }
            $t = if ($owners[$n].tier) { [string]$owners[$n].tier } else { 'explicit' }
            Add-Selection $n $t
        }
        return
    }
    if ($Preset) {
        $old = $legacy[$Preset]
        if ($LegacyCompat -and -not $old) { throw "Unknown legacy preset: $Preset" }
        if ($old -and ($LegacyCompat -or -not $old.canonical_preset)) {
            foreach ($n in $old.resolved_to) { Add-Selection $n 'primary' }
        } else {
            $p = $routes[$Preset]
            if (-not $p -and $old) { $p = $routes[$old.canonical_preset] }
            if (-not $p) { throw "Unknown preset: $Preset" }
            foreach ($tier in $tiers) {
                if ($tier -eq 'supporting' -and -not $IncludeSupporting) { continue }
                if ($tier -eq 'optional' -and -not $IncludeOptional) { continue }
                foreach ($n in $p.tiers.$tier) { Add-Selection $n $tier }
            }
            foreach ($dep in $p.tiers.required_safety_deps) {
                if ($script:activeRequiredSafetyDeps -cnotcontains $dep) { $script:activeRequiredSafetyDeps += $dep }
            }
        }
    }
    foreach ($n in ($Skill -split ',')) { if ($n) { Add-Selection $n.Trim() 'explicit' } }
    # Close over declared dependencies without changing a selected skill's tier.
    for ($i=0; $i -lt $selected.Count; $i++) {
        $n = @($selected.Keys)[$i]
        foreach ($dep in $catalog[$n].dependencies) { Add-Selection $dep 'required_safety_deps' }
    }
    if (-not $selected.Count) { throw 'Empty skill selection.' }
}

function Test-Compatibility($Entry) {
    $agents = @($Agent)
    if ($Agent -eq 'both') { $agents = 'codex','antigravity' }
    foreach ($a in $agents) {
        $state = $Entry.agent_compatibility.$a
        if ($state -eq 'PARTIAL') { Write-Warning "$($Entry.skill_name) PARTIAL on $a. $($Entry.agent_compatibility.notes)" }
        elseif ($state -ne 'COMPATIBLE') { throw "Incompatible or unknown agent support: $($Entry.skill_name) / $a" }
    }
    if ($Entry.security_status -eq 'QUARANTINED') { throw "Quarantined skill: $($Entry.skill_name)" }
}


function Get-GitValue($Dir,[string[]]$Arguments) {
    $ErrorActionPreference = 'Continue'
    $result = & git -C $Dir rev-parse @Arguments 2>$null
    if ($LASTEXITCODE -ne 0) {
        $code = $LASTEXITCODE
        $global:LASTEXITCODE = 0
        if ($code -eq 128 -and $Arguments[0] -eq '--is-inside-work-tree' -and -not (Test-Path -LiteralPath (Join-Path $Dir '.git'))) { return }
        throw "Git rev-parse $Arguments failed (exit $code)."
    }
    if ($result -is [string]) { return $result }
}

function Get-LinkedGitCommonDir($Top,$DotGit) {
    # A .git file can also describe a submodule or a separate Git directory.
    # Require a worktrees/<id> registration pointing back to this checkout.
    $raw = Get-GitValue $Top '--git-common-dir'
    if (-not $raw) { throw 'Unable to resolve the shared Git directory.' }
    $common = Get-PhysicalPath ([IO.Path]::Combine($Top,$raw))
    $pointer = [IO.File]::ReadAllText($DotGit,$utf8).TrimEnd([char]13,[char]10)
    if (-not $pointer.StartsWith('gitdir: ')) { throw "Invalid Git pointer: $DotGit" }
    $admin = Get-PhysicalPath ([IO.Path]::Combine($Top,$pointer.Substring(8)))
    if (-not [IO.Path]::GetDirectoryName($admin).Equals((Join-Path $common 'worktrees'),$comparison)) {
        throw "Unrecognized linked Git directory: $admin"
    }
    $backlink = Join-Path $admin 'gitdir'
    Assert-Physical $backlink
    $back = [IO.File]::ReadAllText($backlink,$utf8).TrimEnd([char]13,[char]10)
    if (-not (Get-PhysicalPath ([IO.Path]::Combine($admin,$back))).Equals($DotGit,$comparison)) {
        throw "Git worktree registration mismatch: $backlink"
    }
    return $common
}

function Sync-GitLocalExclude([bool]$Plan) {
    if ($SkipGitExclude -or -not (Get-Command git -CommandType Application -ErrorAction SilentlyContinue)) { return }
    if ($env:GIT_DIR -or $env:GIT_WORK_TREE -or $env:GIT_COMMON_DIR -or $env:GIT_INDEX_FILE) {
        Write-Warning 'Skipping Git exclude with Git directory/index overrides.'
        return
    }
    $probe = $Target
    while (-not [IO.Directory]::Exists($probe)) { $probe = [IO.Path]::GetDirectoryName($probe) }
    if ((Get-GitValue $probe '--is-inside-work-tree') -ne 'true') { Write-Output 'GIT skip (no working tree)'; return }
    $top = Get-PhysicalPath (Get-GitValue $probe '--show-toplevel')
    if (-not (Test-Within $Target $top) -or (-not $Target.Equals($top,$comparison) -and -not $AllowParentGitExclude)) {
        Write-Output "GIT skip parent repository $top"
        return
    }
    $dotGit = Join-Path $top '.git'
    Assert-Physical $dotGit
    $gitRoot = $dotGit
    if (-not [IO.Directory]::Exists($dotGit)) {
        if (-not $AllowSharedGitExclude) {
            Write-Warning 'Skipping shared/linked Git metadata. Use -AllowSharedGitExclude to update shared info/exclude.'
            return
        }
        $gitRoot = Get-LinkedGitCommonDir $top $dotGit
    }
    $raw = Get-GitValue $top @('--git-path','info/exclude')
    if (-not $raw) { throw 'Unable to resolve Git exclude.' }
    $path = Get-PhysicalPath ([IO.Path]::Combine($top,$raw))
    if (-not $path.Equals((Join-Path $gitRoot 'info/exclude'),$comparison)) {
        Write-Warning "Skipping external Git metadata: $path"
        return
    }
    $prefix = $Target.Substring($top.Length).Trim($sep).Replace($sep,[char]'/')
    if ($prefix) {
        if ($prefix -match '[\[\]*?\\\r\n]') { throw 'Unsafe characters in Git exclude path.' }
        $prefix += '/'
    }
    $kbRel = "${prefix}.domain-kb"
    $skRel = "${prefix}.agents/skills"
    $ErrorActionPreference = 'Continue'
    $pathspecs = @(":(literal)$kbRel",":(literal)${kbRel}/")
    $skPathspecs = @(":(literal)$skRel",":(literal)${skRel}/")
    $trackedKb = & git -C $top -c core.quotePath=false ls-files -z -- @pathspecs 2>$null
    $lsCode = $LASTEXITCODE
    $global:LASTEXITCODE = 0
    if ($lsCode -ne 0) {
        $ErrorActionPreference = 'Stop'
        throw "Git ls-files probe failed for $kbRel (exit $lsCode)."
    }
    $rawTrackedSk = & git -C $top -c core.quotePath=false ls-files -z -- @skPathspecs 2>$null
    $lsSkCode = $LASTEXITCODE
    $global:LASTEXITCODE = 0
    if ($lsSkCode -ne 0) {
        $ErrorActionPreference = 'Stop'
        throw "Git ls-files probe failed for $skRel (exit $lsSkCode)."
    }
    $headCheck = & git -C $top rev-parse --verify HEAD 2>$null
    $hasHead = ($LASTEXITCODE -eq 0)
    $global:LASTEXITCODE = 0
    $stagedKb = if ($hasHead) {
        & git -C $top -c core.quotePath=false diff --cached --name-only -z -- @pathspecs 2>$null
    } else {
        & git -C $top -c core.quotePath=false ls-files --stage -z -- @pathspecs 2>$null
    }
    $stCode = $LASTEXITCODE
    $global:LASTEXITCODE = 0
    $rawStagedSk = if ($hasHead) {
        & git -C $top -c core.quotePath=false diff --cached --name-only -z -- @skPathspecs 2>$null
    } else {
        & git -C $top -c core.quotePath=false ls-files --stage -z -- @skPathspecs 2>$null
    }
    $stSkCode = $LASTEXITCODE
    $global:LASTEXITCODE = 0
    $ErrorActionPreference = 'Stop'
    if ($stCode -ne 0 -or $stSkCode -ne 0) {
        throw "Git staging probe failed for $kbRel / $skRel (exit $stCode / $stSkCode)."
    }

    function Test-BuilderScopedSkillGitPath([string]$RelGitPath) {
        $norm = $RelGitPath.Replace('\','/')
        if ($norm -eq $skRel) { return $true }
        $skPref = "${skRel}/"
        if (-not $norm.StartsWith($skPref,$comparison)) { return $false }
        $rest = $norm.Substring($skPref.Length)
        $slug = ($rest -split '/',2)[0]
        if (-not $slug) { return $true }
        $metaPath = Join-Path (Join-Path (Join-Path $Target '.agents/skills') $slug) '.domain-builder-meta.json'
        $hasMeta = [IO.File]::Exists($metaPath)
        $isManaged = $false
        if ($owners -is [System.Collections.IDictionary]) {
            foreach ($ok in $owners.Keys) { if ([string]$ok -ieq $slug) { $isManaged = $true; break } }
        }
        $isCentral = $false
        if ($catalog -is [System.Collections.IDictionary]) {
            foreach ($ck in $catalog.Keys) { if ([string]$ck -ieq $slug) { $isCentral = $true; break } }
        }
        if (($isManaged -or $isCentral) -and -not $hasMeta) { return $false }
        return $true
    }

    $trackedSkHits = @()
    if ($rawTrackedSk) {
        foreach ($entry in (($rawTrackedSk -join '') -split [char]0)) {
            if ($entry -and (Test-BuilderScopedSkillGitPath $entry)) { $trackedSkHits += $entry }
        }
    }
    $stagedSkHits = @()
    if ($rawStagedSk) {
        foreach ($entry in (($rawStagedSk -join '') -split [char]0)) {
            if (-not $entry) { continue }
            $p = if (-not $hasHead -and $entry.Contains([char]9)) { ($entry -split [char]9,2)[1] } else { $entry }
            if ($p -and (Test-BuilderScopedSkillGitPath $p)) { $stagedSkHits += $p }
        }
    }
    if ($trackedKb -or $stagedKb) {
        Write-Warning "TRACKED_PRIVATE_KNOWLEDGE: $kbRel is tracked or staged in Git index; exclude rules alone will NOT hide already-tracked files."
    }
    if ($trackedSkHits.Count -or $stagedSkHits.Count) {
        Write-Warning "TRACKED_PRIVATE_KNOWLEDGE: $skRel contains tracked or staged builder-scoped skill file(s) in Git index; exclude rules alone will NOT hide already-tracked files."
    }

    function Test-EffectiveIgnore([string]$RepoTop,[string[]]$Probes) {
        $ErrorActionPreference = 'Continue'
        try {
            $ciOut = @(& git -C $RepoTop -c core.quotePath=false check-ignore --no-index -- @Probes 2>$null | ForEach-Object { $_.Trim() } | Where-Object { $_ })
            $ciCode = $LASTEXITCODE
            $global:LASTEXITCODE = 0
            if ($ciCode -eq 1) { return $false }
            if ($ciCode -ne 0) { throw "Git check-ignore failed (exit $ciCode)." }
            foreach ($pTarget in $Probes) {
                if ($ciOut -cnotcontains $pTarget) { return $false }
            }
            return $true
        } finally { $ErrorActionPreference = 'Stop' }
    }

    $probes = @(
        "${prefix}.domain-kb/__privacy_probe__",
        "${prefix}.domain-kb/state.json",
        "${prefix}.domain-kb/source-registry.json",
        "${prefix}.domain-kb/claims.json",
        "${prefix}.domain-kb/research-state.json",
        "${prefix}.domain-kb/index.json",
        "${prefix}.domain-kb/kb.sqlite",
        "${prefix}.domain-kb/conflicts.md",
        "${prefix}.domain-kb/topics/__privacy_probe__.md",
        "${prefix}.agents/__privacy_probe__",
        "${prefix}.agents/skills/__privacy_probe__.md",
        "${prefix}.agents/skills/__privacy_probe__/SKILL.md",
        "${prefix}.agents-tx/__privacy_probe__"
    )
    $rules = "/${prefix}.agents/","/${prefix}.agents-tx/","/${prefix}.domain-kb/"

    if ($Plan) {
        $content = ''
        if ([IO.File]::Exists($path)) {
            $file = Get-Item -LiteralPath $path -Force
            if ($file.LinkType) { throw "Linked Git exclude refused: $path" }
            $content = [IO.File]::ReadAllText($path,$utf8)
        }
        $lines = $content -split '\r?\n'
        $add = @($rules | Where-Object { $lines -cnotcontains $_ })
        if (-not $add.Count) {
            if (-not (Test-EffectiveIgnore $top $probes)) {
                throw "NEGATED_BY_GITIGNORE: .domain-kb/, .agents/, or .agents-tx/ is un-ignored despite info/exclude."
            }
            Write-Output 'GIT unchanged'
            return
        }
        Write-Output "GIT append $path [$($add -join ', ')]"
        return
    }

    Assert-Physical $gitRoot
    $infoDir = Join-Path $gitRoot 'info'
    Assert-Physical $infoDir
    [void][IO.Directory]::CreateDirectory($infoDir)
    Assert-Physical $infoDir
    $lockPath = Join-Path $infoDir '.domain-skill-builder-exclude.lock'
    if ([IO.File]::Exists($lockPath) -or [IO.Directory]::Exists($lockPath)) { Assert-Physical $lockPath }
    $lockStream = $null
    for ($attempt = 0; $attempt -lt 20; $attempt++) {
        try {
            $lockStream = [IO.File]::Open($lockPath,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None)
            break
        } catch [IO.IOException] {
            if ([IO.File]::Exists($lockPath)) { Assert-Physical $lockPath }
            Start-Sleep -Milliseconds 50
        }
    }
    if (-not $lockStream) { throw "Could not acquire shared Git exclude lock: $lockPath" }
    try {
        $pidBytes = $utf8.GetBytes("$PID`n")
        $lockStream.Write($pidBytes,0,$pidBytes.Length)
        $lockStream.Flush()
        $lockStream.Dispose()
        $lockStream = $null

        if ([IO.File]::Exists($path)) {
            Assert-Physical $path
            $file = Get-Item -LiteralPath $path -Force
            if ($file.LinkType) { throw "Linked Git exclude refused: $path" }
            $content = [IO.File]::ReadAllText($path,$utf8)
        }
        $lines = $content -split '\r?\n'
        $add = @($rules | Where-Object { $lines -cnotcontains $_ })
        if (-not $add.Count) {
            Write-Output 'GIT unchanged'
        } else {
            Write-Output "GIT append $path [$($add -join ', ')]"
            $nl = [Environment]::NewLine
            $start = ''
            if ($content -and -not $content.EndsWith([string][char]10)) { $start = $nl }
            $newContent = $content + $start + ($add -join $nl) + $nl
            $tmpExclude = Join-Path $infoDir (".exclude." + [IO.Path]::GetRandomFileName() + ".tmp")
            [IO.File]::WriteAllText($tmpExclude,$newContent,$utf8)
            try {
                if ([IO.File]::Exists($path)) {
                    [IO.File]::Replace($tmpExclude,$path,[NullString]::Value)
                } else {
                    [IO.File]::Move($tmpExclude,$path)
                }
            } finally {
                if ([IO.File]::Exists($tmpExclude)) { [IO.File]::Delete($tmpExclude) }
            }
        }
    } finally {
        if ($lockStream) { $lockStream.Dispose() }
        if ([IO.File]::Exists($lockPath)) { [IO.File]::Delete($lockPath) }
    }
    if (-not (Test-EffectiveIgnore $top $probes)) {
        throw "NEGATED_BY_GITIGNORE: .domain-kb/, .agents/, or .agents-tx/ is un-ignored despite info/exclude."
    }
}

function Read-Owners {
    $script:ledgerRequiredSafetyDeps = @()
    $script:ledgerLegacyCompat = $false
    $script:ledgerPresetApplied = $null
    $script:managedInstructions = @{}
    if (-not [IO.File]::Exists($ledger)) { return }
    $state = Read-JsonFile $ledger
    if ($state.schema_version -ne '5.0.0' -or $state.project_path -ne $Target -or
        $state.managed_skills -isnot [array]) { throw "Invalid or foreign ownership ledger: $ledger" }
    if ($null -ne $state.preset_applied) { $script:ledgerPresetApplied = [string]$state.preset_applied }
    if ($null -ne $state.legacy_compat) { $script:ledgerLegacyCompat = [bool]$state.legacy_compat }
    if ($null -ne $state.required_safety_deps) {
        if ($state.required_safety_deps -isnot [array]) { throw "Invalid required_safety_deps in ledger: $ledger" }
        foreach ($dep in $state.required_safety_deps) {
            Assert-Name $dep
            if ($script:ledgerRequiredSafetyDeps -cnotcontains $dep) { $script:ledgerRequiredSafetyDeps += $dep }
        }
    } elseif ($state.preset_applied -and -not $script:ledgerLegacyCompat) {
        $presetObj = $routes[$state.preset_applied]
        if ($presetObj -and (-not $legacy[$state.preset_applied] -or $legacy[$state.preset_applied].canonical_preset)) {
            foreach ($dep in $presetObj.tiers.required_safety_deps) {
                if ($script:ledgerRequiredSafetyDeps -cnotcontains $dep) { $script:ledgerRequiredSafetyDeps += $dep }
            }
        }
    }
    foreach ($row in $state.managed_skills) {
        $n = $row.skill_name
        Assert-Name $n
        if ($owners.ContainsKey($n) -or $row.tree_sha256 -notmatch '\A[a-f0-9]{64}\z' -or
            ($catalog[$n] -and $catalog[$n].skill_name -cne $n)) { throw "Invalid ownership or case collision: $n" }
        $owners[$n] = $row
    }
    if ($null -ne $state.managed_instructions) {
        if ($state.managed_instructions -isnot [array]) { throw "Invalid managed_instructions in ledger: $ledger" }
        foreach ($inst in $state.managed_instructions) {
            $p = [string]$inst.path
            if ($p -notin @('AGENTS.md','rules/language-policy.md','policies/skill-routing.md') -or $inst.sha256 -notmatch '\A[a-f0-9]{64}\z') {
                throw "Invalid managed_instructions entry: $p"
            }
            $script:managedInstructions[$p] = $inst
        }
    }
}

function Get-ExpectedMeta($Entry) {
    $h = Get-ExpectedHash $Entry
    $impl = if ($Entry.verification_evidence -and $Entry.verification_evidence.implementation_version) {
        [string]$Entry.verification_evidence.implementation_version
    } else { [string]$Entry.version }
    $rel = if ($Entry.verification_evidence -and $Entry.verification_evidence.release_version) {
        [string]$Entry.verification_evidence.release_version
    } else { [string]$manifest.library_version }
    return [pscustomobject]@{ hash=$h; version=[string]$Entry.version; impl=$impl; rel=$rel }
}

function Get-SkillState($OwnerRow, $Entry, $ActualHash) {
    if (-not $OwnerRow) {
        if ($ActualHash) { return 'UNMANAGED' }
        return 'MISSING'
    }
    if (-not $ActualHash) { return 'MISSING' }
    if ($ActualHash -cne $OwnerRow.tree_sha256) { return 'MODIFIED' }
    if (-not $Entry) {
        if ($script:retiredSkills -contains $OwnerRow.skill_name) { return 'RETIRED-PRESERVED' }
        return 'CONFLICT'
    }
    $exp = Get-ExpectedMeta $Entry
    $implOk = [bool]$OwnerRow.implementation_version -and ($OwnerRow.implementation_version -ceq $exp.impl)
    $relOk = [bool]$OwnerRow.release_version -and ($OwnerRow.release_version -ceq $exp.rel)
    if ($ActualHash -ceq $exp.hash -and $OwnerRow.version -ceq $exp.version -and $implOk -and $relOk) {
        return 'UP-TO-DATE'
    }
    return 'OUTDATED'
}

function Get-PolicyPayloads {
    $polDir = Get-PhysicalPath $PoliciesRoot
    $polFile = Join-Path $polDir 'language-policy.md'
    Assert-Physical $polFile
    if (-not [IO.File]::Exists($polFile)) { return @{} }
    $raw = [IO.File]::ReadAllText($polFile, $utf8).Replace("`r`n","`n").TrimEnd("`n") + "`n"
    $ruleText = "---`ndescription: Shared language policy - English internal instructions, Vietnamese default responses`n---`n`n" + $raw
    $agentsText = "<!-- personal-ai-skills-library:language-policy:start -->`n" + $raw + "<!-- personal-ai-skills-library:language-policy:end -->`n"
    $payloads = [ordered]@{
        'rules/language-policy.md' = $utf8.GetBytes($ruleText)
    }
    $routeFile = Join-Path $polDir 'skill-routing.md'
    if ([IO.File]::Exists($routeFile)) {
        Assert-Physical $routeFile
        $routeRaw = [IO.File]::ReadAllText($routeFile, $utf8).Replace("`r`n","`n").TrimEnd("`n") + "`n"
        $payloads['policies/skill-routing.md'] = $utf8.GetBytes($routeRaw)
        $routingPtr = @(
            '## Operating Principles & On-Demand Routing'
            ''
            '- **Explicit Intent First:** Direct user requests, commands, or named formats override default heuristics.'
            '- **Local-First:** Inspect and cite local workspace sources before external search; never fabricate results or citations.'
            '- **Token Efficiency:** Match frontmatter first; load only needed skills/references—never preload full policies or references.'
            '- **Routing Policy (On-Demand):** Read `.agents/policies/skill-routing.md` (or `policies/skill-routing.md` at library root) only when disambiguating overlapping clusters.'
        ) -join "`n"
        $agentsText += "`n<!-- personal-ai-skills-library:skill-routing:start -->`n" + $routingPtr + "`n<!-- personal-ai-skills-library:skill-routing:end -->`n"
    }
    $payloads['AGENTS.md'] = $utf8.GetBytes($agentsText)
    return $payloads
}

function Get-PolicyChanges {
    if ($SkipLanguagePolicy) { return }
    $payloads = Get-PolicyPayloads
    if (-not $payloads.Count) { return }
    foreach ($key in $payloads.Keys) {
        [byte[]]$bytes = $payloads[$key]
        $targetHash = Get-BytesHash $bytes
        $live = Get-LivePath $key
        $before = Get-PathHash $live
        $managed = $script:managedInstructions[$key]
        if ([IO.Directory]::Exists($live)) {
            Write-Warning "CONFLICT [UNMANAGED]: expected file at $live"
            continue
        }
        if ($before -and -not $managed) {
            if ($key -eq 'AGENTS.md') {
                Write-Host "PRESERVE existing user AGENTS.md (UNMANAGED - untouched; Antigravity uses .agents/rules/language-policy.md & .agents/policies/skill-routing.md; append snippet manually for Codex CLI if desired)"
            } else {
                Write-Warning "PRESERVE existing unmanaged rule: $live"
            }
            continue
        }
        if ($before -and $managed) {
            if ($before -cne $managed.sha256) {
                if ($key -eq 'AGENTS.md') {
                    Write-Warning "CONFLICT [MODIFIED]: user-modified AGENTS.md preserved (use manual diff against .agents/rules/language-policy.md & .agents/policies/skill-routing.md; -Force does not overwrite user-edited AGENTS.md)."
                    Write-Host "PRESERVE existing user AGENTS.md (MODIFIED - untouched; manual merge required, even with -Force)"
                    continue
                }
                if (-not $Force) {
                    Write-Host "PRESERVE existing user $key (MODIFIED - untouched; use -Force to back up and replace)"
                    continue
                }
                Write-Warning "CONFLICT [MODIFIED]: backing up $live before replacement."
            } elseif ($before -ceq $targetHash) {
                Write-Host "SKIP [UP-TO-DATE] $live"
                continue
            } elseif (-not $Upgrade -and -not $Force) {
                Write-Warning "OUTDATED: $live (run -Upgrade -Preview)"
                Write-Host "SKIP [OUTDATED] $live"
                continue
            }
        }
        $action = if (-not $before) { 'INSTALL' } elseif ($Upgrade) { 'UPGRADE' } else { 'BACKUP + REPLACE' }
        Write-Host "$action [language-policy] $key -> $live ($targetHash)"
        $script:stagedBlobs[$key] = $bytes
        $script:managedInstructions[$key] = [pscustomobject]@{
            path=$key; mode='managed_file'; policy_version=$script:policyVersion; sha256=$targetHash
        }
        New-Change $key $before $targetHash
    }
}

function Get-RequiredSkills($Name) {
    if (-not $catalog.ContainsKey($Name)) {
        $rowMissing = $owners[$Name]
        if ($rowMissing -and -not $script:ledgerLegacyCompat -and $rowMissing.tier -in 'primary','supporting','optional') {
            foreach ($dep in $script:ledgerRequiredSafetyDeps) { $dep }
        }
        return
    }
    foreach ($dep in $catalog[$Name].dependencies) { $dep }
    $row = $owners[$Name]
    if (-not $script:ledgerLegacyCompat -and $row -and $row.tier -in 'primary','supporting','optional') {
        foreach ($p in $manifest.presets) {
            if ($p.tiers.primary -contains $Name -or $p.tiers.supporting -contains $Name -or $p.tiers.optional -contains $Name) {
                foreach ($dep in $p.tiers.required_safety_deps) {
                    if ($script:ledgerRequiredSafetyDeps -contains $dep) { $dep }
                }
            }
        }
    }
}

function Get-ExpectedHash($Entry) {
    if (-not $Entry.checksum -or $Entry.checksum -cnotmatch '\A[a-f0-9]{64}\z') {
        throw "Missing or unpinned manifest SHA-256 for $($Entry.skill_name)."
    }
    return $Entry.checksum
}

function Test-Installed {
    if (-not [IO.File]::Exists($ledger)) { throw "Missing ownership ledger: $ledger" }
    $failures = 0
    foreach ($n in ($owners.Keys | Sort-Object)) {
        $entry = $catalog[$n]
        $dest = Join-Path $destRoot $n
        $actual = Get-PathHash $dest
        $state = Get-SkillState $owners[$n] $entry $actual
        $depsOk = $true
        if ($entry) {
            foreach ($dep in $entry.dependencies) { if (-not $owners[$dep]) { $depsOk = $false } }
        }
        if ($state -eq 'UP-TO-DATE' -and $depsOk) {
            Write-Output "VERIFIED $n $actual [UP-TO-DATE]"
        } elseif ($state -eq 'RETIRED-PRESERVED') {
            Write-Warning "RETIRED-PRESERVED $n (retired in V5.1.1; local files and ledger entry preserved - run -Remove $n if no longer needed)"
            Write-Output "VERIFIED $n $actual [RETIRED-PRESERVED]"
        } elseif ($state -eq 'OUTDATED') {
            $exp = Get-ExpectedMeta $entry
            Write-Warning "OUTDATED $n (installed $($owners[$n].release_version)/$($owners[$n].implementation_version), library $($exp.rel)/$($exp.impl) - run -Upgrade -Preview)"
            $failures++
        } elseif ($state -eq 'MODIFIED') {
            Write-Warning "MODIFIED $n (actual $actual != ledger $($owners[$n].tree_sha256))"
            $failures++
        } elseif ($state -eq 'MISSING') {
            Write-Warning "MISSING $n (expected $($owners[$n].tree_sha256))"
            $failures++
        } else {
            Write-Warning "CONFLICT $n (state=$state, depsOk=$depsOk, actual $actual)"
            $failures++
        }
    }
    if ([IO.Directory]::Exists($destRoot)) {
        foreach ($item in Get-ChildrenSafe $destRoot) {
            if ($item.PSIsContainer -and -not $owners.ContainsKey($item.Name)) {
                Write-Warning "UNMANAGED $($item.Name) (not tracked in installed-skills.json)"
            }
        }
    }
    if ($script:managedInstructions.Count -gt 0) {
        $payloads = if (-not $SkipLanguagePolicy) { Get-PolicyPayloads } else { @{} }
        foreach ($k in ($script:managedInstructions.Keys | Sort-Object)) {
            $inst = $script:managedInstructions[$k]
            $live = Get-LivePath $k
            $actual = Get-PathHash $live
            if (-not $actual) {
                Write-Warning "MISSING instruction $k"
                $failures++
            } elseif ($actual -cne $inst.sha256) {
                Write-Warning "MODIFIED instruction $k (actual $actual != ledger $($inst.sha256))"
                $failures++
            } elseif ($payloads.Contains($k) -and $actual -cne (Get-BytesHash $payloads[$k])) {
                Write-Warning "OUTDATED instruction $k (run -Upgrade -Preview)"
                $failures++
            } else {
                Write-Output "VERIFIED $k $actual [UP-TO-DATE]"
            }
        }
    }
    if ($owners.Count -gt 0) {
        foreach ($reqDep in ($script:ledgerRequiredSafetyDeps | Sort-Object -Unique)) {
            if (-not $owners.ContainsKey($reqDep)) {
                Write-Warning "Verification failed: missing required safety dependency '$reqDep'"
                $failures++
            }
        }
    }
    if ($failures) { throw "$failures item(s) failed verification." }
}

function New-Change($Name,$Before,$After) {
    [pscustomobject]@{name=$Name; before=$Before; after=$After}
}

function Get-Changes {
    if ($Remove) {
        foreach ($raw in ($Remove -split ',')) {
            $n = $raw.Trim()
            if (-not $owners[$n]) { throw "CONFLICT: refusing unmanaged removal: $n" }
            $selected[$owners[$n].skill_name] = $true
        }
        foreach ($other in $owners.Keys) {
            if ($selected.Contains($other)) { continue }
            foreach ($dep in Get-RequiredSkills $other) {
                if ($selected.Contains($dep)) {
                    if (-not $Force) { throw "Required safety dependency $dep needed by $other. Remove together or use -Force." }
                    Write-Warning "Removing $dep while $other remains."
                }
            }
        }
    } else { Resolve-Selection }
    foreach ($n in $selected.Keys) {
        $dest = Join-Path $destRoot $n
        $before = Get-PathHash $dest
        if ([IO.File]::Exists($dest)) { throw "CONFLICT: expected a directory at $dest" }
        if ($before -and (Get-Item -LiteralPath $dest -Force).Name -cne $n) {
            throw "Destination case collision: $dest"
        }
        if ($Remove) {
            if (-not $before) { throw "Managed directory missing: $dest" }
            if ($owners[$n].tree_sha256 -ne $before) {
                if (-not $Force) { throw "Modified skill: $dest. Use -Force to back up and remove." }
                Write-Warning "Backing up modified skill: $dest"
            }
            Write-Host "BACKUP + REMOVE $dest"
            $owners.Remove($n)
            New-Change $n $before $null
            continue
        }
        $entry = $catalog[$n]
        Test-Compatibility $entry
        $src = Join-Path $SkillsRoot $n
        $md = Join-Path $src 'SKILL.md'
        Assert-Physical $md
        if (-not [IO.File]::Exists($md) -or (Get-Item -LiteralPath $md -Force).Length -eq 0) { throw "Missing or empty $md" }
        if ((Get-Item -LiteralPath $src -Force).Name -cne $n) { throw "Source case mismatch: $src" }
        $hash = Get-ExpectedHash $entry
        if ((Get-PathHash $src) -ne $hash) { throw "Manifest SHA-256 mismatch: $src" }
        if ($before -and -not $owners[$n]) {
            if (-not $Force) { throw "CONFLICT [UNMANAGED]: $dest. Use -Force for backup and replacement." }
            Write-Warning "CONFLICT [UNMANAGED]: backing up unmanaged $dest before replacement."
        }
        $exp = Get-ExpectedMeta $entry
        $state = Get-SkillState $owners[$n] $entry $before
        if ($before) {
            if ($state -eq 'MODIFIED') {
                if (-not $Force) {
                    Write-Warning "MODIFIED (preserved): $dest"
                    Write-Host "SKIP [MODIFIED] $dest"
                    continue
                }
                Write-Warning "CONFLICT [MODIFIED]: backing up modified $dest before replacement."
            } elseif ($state -eq 'UP-TO-DATE') {
                if (-not $Force) {
                    Write-Host "SKIP [UP-TO-DATE] $dest"
                    continue
                }
            } elseif ($state -eq 'OUTDATED') {
                if (-not $Upgrade -and -not $Force) {
                    Write-Warning "OUTDATED: $dest (installed $($owners[$n].release_version)/$($owners[$n].implementation_version) != library $($exp.rel)/$($exp.impl) - run -Upgrade -Preview)"
                    Write-Host "SKIP [OUTDATED] $dest"
                    continue
                }
            }
        }
        $action = 'INSTALL'
        if ($before -and $state -eq 'OUTDATED' -and $Upgrade -and -not $Force) { $action = 'UPGRADE' }
        elseif ($before) { $action = 'BACKUP + REPLACE' }
        elseif ($Upgrade -and $owners[$n]) { $action = 'REPAIR [MISSING]' }
        Write-Host "$action [$($selected[$n])] $src -> $dest ($hash)"
        $savedTier = if ($Upgrade -and -not $Preset -and -not $Skill -and $owners[$n] -and $owners[$n].tier) {
            [string]$owners[$n].tier
        } else { $selected[$n] }
        $owners[$n] = [pscustomobject]@{skill_name=$n;version=$exp.version;implementation_version=$exp.impl;release_version=$exp.rel;tier=$savedTier;tree_sha256=$hash}
        New-Change $n $before $hash
    }
    if (-not $Remove) { Get-PolicyChanges }
}

function Get-LedgerText {
    $agentTarget = $Agent.ToLowerInvariant()
    if ($Agent -eq 'both') { $agentTarget = 'shared-agents' }
    $rows = @(foreach ($n in ($owners.Keys | Sort-Object)) { $owners[$n] })
    $instRows = @(foreach ($k in ($script:managedInstructions.Keys | Sort-Object)) { $script:managedInstructions[$k] })
    $savedReq = @($script:activeRequiredSafetyDeps | Where-Object { $_ } | Sort-Object -Unique)
    if ($Remove) {
        if ($owners.Count -eq 0 -or $script:ledgerLegacyCompat) {
            $savedReq = @()
        } else {
            $recomputed = @()
            foreach ($dep in $script:ledgerRequiredSafetyDeps) {
                $stillNeeded = $false
                foreach ($remName in $owners.Keys) {
                    $remRow = $owners[$remName]
                    if ($remRow.tier -notin 'primary','supporting','optional') { continue }
                    if (-not $catalog.ContainsKey($remName)) {
                        $stillNeeded = $true
                        break
                    }
                    foreach ($p in $manifest.presets) {
                        if (($p.tiers.primary -contains $remName -or $p.tiers.supporting -contains $remName -or $p.tiers.optional -contains $remName) -and
                            ($p.tiers.required_safety_deps -contains $dep)) {
                            $stillNeeded = $true
                            break
                        }
                    }
                    if ($stillNeeded) { break }
                }
                if ($stillNeeded) { $recomputed += $dep }
            }
            $savedReq = @($recomputed | Sort-Object -Unique)
        }
    }
    $isLegacy = if ($Preset) { [bool]$LegacyCompat } else { [bool]$script:ledgerLegacyCompat }
    $appliedPreset = if ($Preset) { $Preset } else { $script:ledgerPresetApplied }
    $obj = [ordered]@{
        schema_version='5.0.0'; project_path=$Target; agent_target=$agentTarget
        preset_applied=$appliedPreset; include_supporting=[bool]$IncludeSupporting
        legacy_compat=$isLegacy; required_safety_deps=$savedReq
        installed_at=[datetime]::UtcNow.ToString('o'); managed_skills=$rows
    }
    if ($instRows.Count -gt 0) { $obj['managed_instructions'] = $instRows }
    return ($obj | ConvertTo-Json -Depth 12)
}


# The journal stores hashes and leaf names, never arbitrary move destinations.
function Get-LivePath($Name) {
    if ($Name -ceq '.agents') { return $agentsDir }
    if ($Name -ceq 'installed-skills.json') { return $ledger }
    if ($Name -ceq 'rules/language-policy.md') { return (Join-Path (Join-Path $agentsDir 'rules') 'language-policy.md') }
    if ($Name -ceq 'policies/skill-routing.md') { return (Join-Path (Join-Path $agentsDir 'policies') 'skill-routing.md') }
    if ($Name -ceq 'AGENTS.md') { return (Join-Path $Target 'AGENTS.md') }
    Assert-Name $Name
    return Join-Path $destRoot $Name
}

function Move-Entry($From,$To) {
    Assert-Physical $From
    Assert-Physical $To
    if ([IO.Directory]::Exists($From)) { [IO.Directory]::Move($From,$To) }
    else { [IO.File]::Move($From,$To) }
}

function Save-Journal($Dir,$Journal,$Phase) {
    $Journal.phase = $Phase
    $path = Join-Path $Dir 'journal.json'
    $tmp = Join-Path $Dir ([guid]::NewGuid().ToString('N')+'.tmp')
    Assert-Physical $path
    [IO.File]::WriteAllText($tmp,($Journal | ConvertTo-Json -Depth 10),$utf8)
    if ([IO.File]::Exists($path)) { [IO.File]::Replace($tmp,$path,[NullString]::Value) }
    else { [IO.File]::Move($tmp,$path) }
}

function Clear-Stage($Dir) {
    $stage = Join-Path $Dir 'stage'
    Assert-Physical $stage
    if (-not [IO.Directory]::Exists($stage)) { return }
    if ([IO.Directory]::GetFileSystemEntries($stage).Length) {
        # Keep interrupted builds outside discovery for forensic inspection.
        Move-Entry $stage (Join-Path $Dir 'aborted-stage')
    } else { [IO.Directory]::Delete($stage,$false) }
}

function Undo-Transaction($Dir,$Journal,[bool]$Plan) {
    $old = Join-Path $Dir 'backup'
    $undo = Join-Path $Dir 'undone'
    $phase = $Journal.phase
    if ($phase -notin 'staging','swapping','committed','undoing') { throw "Cannot undo phase $phase" }
    Write-Host "ROLLBACK $($Journal.tx_id) from $phase"
    if ($phase -ne 'staging') {
        # Renames can finish immediately before interruption. Infer progress
        # from the backup and live hashes, including the ownership ledger.
        $moves = @()
        $seen = @{}
        foreach ($op in $Journal.changes) {
            $n = $op.name
            $live = Get-LivePath $n
            if ($seen[$n] -or (-not $op.before -and -not $op.after) -or
                ($n -eq '.agents' -and $Journal.changes.Count -ne 1)) { throw 'Invalid transaction entry.' }
            $seen[$n] = $true
            $saved = Join-Path $old $n
            $displaced = Join-Path $undo $n
            $prior = Get-PathHash $saved
            $current = Get-PathHash $live
            # If the stage still exists, this transaction never published it.
            # A newly appeared destination belongs to someone else.
            $published = $false
            if ($phase -in 'swapping','undoing' -and $op.after) {
                $staged = Join-Path (Join-Path $Dir 'stage') $n
                Assert-Physical $staged
                $published = -not ([IO.File]::Exists($staged) -or [IO.Directory]::Exists($staged))
                if (-not $published -and -not $prior -and -not $op.before) { continue }
            }
            if ($op.before -and -not $prior) {
                if ($phase -eq 'committed' -or $current -ne $op.before) { throw "Missing backup: $saved" }
                continue
            }
            if ($prior -ne $op.before) { throw "Backup hash mismatch: $saved" }
            if ($current -ne $op.after -and ($current -or $phase -eq 'committed') -and -not $published) {
                throw "CONFLICT: live path changed after transaction: $live"
            }
            if ($published -and $current -and $current -ne $op.after) {
                Write-Warning "Preserving unexpected post-swap contents in $displaced"
            }
            if ($current) {
                if (Get-PathHash $displaced) { throw "Refusing to overwrite: $displaced" }
                $moves += @{From=$live;To=$displaced}
            }
            if ($prior) { $moves += @{From=$saved;To=$live} }
        }
        foreach ($move in $moves) { Write-Host "MOVE $($move.From) -> $($move.To)" }
        if ($Plan) { return }
        Assert-Physical $undo
        [void][IO.Directory]::CreateDirectory($undo)
        Save-Journal $Dir $Journal 'undoing'
        foreach ($move in $moves) {
            [void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($move.To))
            Move-Entry @move
        }
        if (-not $seen['.agents']) {
            $rulesDir = Join-Path $agentsDir 'rules'
            $policiesDir = Join-Path $agentsDir 'policies'
            $hadRules = [bool]$Journal.had_rules
            $hadPolicies = [bool]$Journal.had_policies
            foreach ($path in @($rulesDir,$policiesDir,$destRoot,$agentsDir)) {
                $existed = $Journal.had_agents
                if ($path -eq $destRoot) { $existed = $Journal.had_skills }
                elseif ($path -eq $rulesDir) { $existed = $hadRules }
                elseif ($path -eq $policiesDir) { $existed = $hadPolicies }
                if (-not $existed -and [IO.Directory]::Exists($path) -and
                    -not [IO.Directory]::GetFileSystemEntries($path).Length) {
                    Assert-Physical $path
                    [IO.Directory]::Delete($path,$false)
                }
            }
        }
    }
    if ($Plan) { Write-Host "Retire staging in $Dir"; return }
    Clear-Stage $Dir
    Save-Journal $Dir $Journal 'rolled_back'
}

function Invoke-Transaction($Dir,$Changes,$LedgerText) {
    $stage = Join-Path $Dir 'stage'
    $old = Join-Path $Dir 'backup'
    $rulesDir = Join-Path $agentsDir 'rules'
    $policiesDir = Join-Path $agentsDir 'policies'
    $j = [pscustomobject]@{
        tx_id=[IO.Path]::GetFileName($Dir); project_path=$Target; phase='staging'
        had_agents=[IO.Directory]::Exists($agentsDir); had_skills=[IO.Directory]::Exists($destRoot)
        had_rules=[IO.Directory]::Exists($rulesDir); had_policies=[IO.Directory]::Exists($policiesDir); changes=$Changes
    }
    Assert-Physical $Dir
    if (Test-Path -LiteralPath $Dir) { throw "Transaction already exists: $Dir" }
    [void][IO.Directory]::CreateDirectory($Dir)
    Save-Journal $Dir $j 'staging'
    try {
        [void][IO.Directory]::CreateDirectory($stage)
        [void][IO.Directory]::CreateDirectory($old)
        foreach ($op in $Changes) {
            if (-not $op.after) { continue }
            $dst = Join-Path $stage $op.name
            [void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($dst))
            if ($op.name -eq 'installed-skills.json') {
                [IO.File]::WriteAllText($dst,$LedgerText,$utf8)
                if ((Get-PathHash $dst) -ne $op.after) { throw 'Staged ownership ledger mismatch.' }
            } elseif ($script:stagedBlobs.ContainsKey($op.name)) {
                [IO.File]::WriteAllBytes($dst,$script:stagedBlobs[$op.name])
                if ((Get-PathHash $dst) -ne $op.after) { throw "Staged policy file mismatch: $($op.name)" }
            } else {
                $src = $restoreSource
                if ($op.name -ne '.agents') { $src = Join-Path $SkillsRoot $op.name }
                Assert-Physical $src
                Copy-Item -LiteralPath $src -Destination $dst -Recurse -Force -Confirm:$false
                Assert-DirectoryHashParity $src $dst $op.after
            }
        }
        foreach ($op in $Changes) {
            if ((Get-PathHash (Get-LivePath $op.name)) -ne $op.before) { throw "Concurrent modification: $($op.name)" }
        }
        Save-Journal $Dir $j 'swapping'
        if (-not $Restore) {
            Assert-Physical $destRoot
            [void][IO.Directory]::CreateDirectory($destRoot)
            if ($Changes | Where-Object { $_.name -ceq 'rules/language-policy.md' -and $_.after }) {
                Assert-Physical $rulesDir
                [void][IO.Directory]::CreateDirectory($rulesDir)
            }
            if ($Changes | Where-Object { $_.name -ceq 'policies/skill-routing.md' -and $_.after }) {
                Assert-Physical $policiesDir
                [void][IO.Directory]::CreateDirectory($policiesDir)
            }
        }
        $count = 0
        foreach ($op in $Changes) {
            $live = Get-LivePath $op.name
            if ($op.before) {
                $bakDst = Join-Path $old $op.name
                [void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($bakDst))
                Move-Entry $live $bakDst
            }
            if ($op.after) {
                [void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($live))
                Move-Entry (Join-Path $stage $op.name) $live
            }
            if ((Get-PathHash $live) -ne $op.after) { throw "Post-swap mismatch: $live" }
            if ($op.name -notin @('installed-skills.json','rules/language-policy.md','policies/skill-routing.md','AGENTS.md')) {
                $count++
                if ($TestSimulateFailureAfterSkill -eq $count) { throw "Simulated failure after skill $count" }
            }
        }
        Clear-Stage $Dir
        Save-Journal $Dir $j 'committed'
    } catch {
        $failure = $_
        try { Undo-Transaction $Dir (Read-JsonFile (Join-Path $Dir 'journal.json')) $false }
        catch { throw "Transaction failed ($failure). Rollback needs -Recover: $_" }
        throw $failure
    }
    Write-Output "COMMITTED $($j.tx_id)"
}

function Get-Transactions {
    if (-not [IO.Directory]::Exists($txRoot)) { return }
    foreach ($folder in Get-ChildrenSafe $txRoot) {
        if (-not $folder.PSIsContainer -or $folder.Name -cnotmatch $txPattern) { continue }
        $path = Join-Path $folder.FullName 'journal.json'
        if (-not [IO.File]::Exists($path)) { continue }
        $journal = Read-JsonFile $path
        if ($journal.tx_id -cne $folder.Name -or $journal.project_path -ne $Target -or
            $journal.changes -isnot [array]) { throw "Invalid journal: $path" }
        $journal
    }
}


$install = [bool]($Skill -or $Preset -or $Upgrade)
$browse = [bool]($List -or $Search -or $Info -or $ListPresets)
$actions = @($install,$browse,$Verify,$Backup,$Restore,$Recover,$Rollback,[bool]$Remove) | Where-Object { $_ }
if (@($actions).Count -ne 1) { throw 'Choose one action: -List/-Search/-Info/-ListPresets, -Skill/-Preset/-Upgrade, -Remove, -Verify, -Backup, -Restore, -Recover or -Rollback.' }
$SkillsRoot = Get-PhysicalPath $SkillsRoot
$manifest = $null
if ($browse -or $install -or $Remove -or $Verify) {
    $ManifestPath = Get-PhysicalPath $ManifestPath
    if ([IO.File]::Exists($ManifestPath)) {
        $manifest = Read-JsonFile $ManifestPath
        Import-Catalog $manifest
    } elseif ($browse -and -not $ListPresets) {
        Write-Warning "Missing manifest $ManifestPath. Read-only SKILL.md inspection of $SkillsRoot only."
        foreach ($folder in Get-ChildrenSafe $SkillsRoot) {
            if (-not $folder.PSIsContainer) { continue }
            $n = $folder.Name
            Assert-Name $n
            if ($Info -and $Info -ne $n) { continue }
            $data = Get-Frontmatter $n
            $catalog[$n] = [pscustomobject]@{skill_name=$n;description=$data.description;category=$data.category}
        }
    } else { throw "Missing V5 manifest $ManifestPath. Supply -ManifestPath or inspect -SkillsRoot with -List." }
}

if ($browse) {
    if ($ListPresets) {
        foreach ($p in $manifest.presets) {
            $counts = foreach ($tier in $tiers) { "$tier=$($p.tiers.$tier.Count)" }
            "$($p.canonical_id) aliases=[$($p.aliases -join ', ')] $($counts -join ' ')"
        }
        foreach ($key in ($legacy.Keys | Sort-Object)) {
            $route = $legacy[$key]
            "V4.1 $key -> $($route.canonical_preset) [$($route.resolved_to -join ', ')]"
        }
    }
    if ($Info) {
        $n = Get-SkillName $Info
        [ordered]@{manifest=$catalog[$n];frontmatter=(Get-Frontmatter $n)} | ConvertTo-Json -Depth 100
    } elseif ($List -or $Search) {
        foreach ($n in ($catalog.Keys | Sort-Object)) {
            $s = $catalog[$n]
            $line = "$n [$($s.category)] $($s.description)"
            if ($Search -and $line.IndexOf($Search,[StringComparison]::OrdinalIgnoreCase) -lt 0) { continue }
            if ($Detailed) { $s | ConvertTo-Json -Depth 100 } else { $line }
        }
    }
    return
}

if (-not $Target -or $Target -match '(^|[\\/])\.\.([\\/]|$)') { throw 'Supply an explicit project -Target without parent traversal.' }
$Target = Get-PhysicalPath $Target
if ($Target -eq [IO.Path]::GetPathRoot($Target) -or [IO.File]::Exists($Target) -or
    (Test-Within $Target $SkillsRoot)) { throw "Unsafe project target: $Target" }
$agentsDir = Join-Path $Target '.agents'
$destRoot = Join-Path $agentsDir 'skills'
$ledger = Join-Path $agentsDir 'installed-skills.json'
$txRoot = Join-Path $Target '.agents-tx'
$backups = Join-Path $txRoot 'backups'
$txPattern = '\A[0-9]{8}T[0-9]{9}Z-[a-f0-9]{32}\z'
$txId = [datetime]::UtcNow.ToString("yyyyMMdd'T'HHmmssfff'Z'") + '-' + [guid]::NewGuid().ToString('N')
$txDir = Join-Path $txRoot $txId
if ((Test-Within $SkillsRoot $agentsDir) -or (Test-Within $SkillsRoot $txRoot)) { throw 'Target overlaps the source library.' }
if ($dry) { Write-Output "PREVIEW $Target (no changes)" }

# A named mutex serializes planning, recovery and publication without a lockfile.
$lockKey = Get-BytesHash $utf8.GetBytes($Target.ToUpperInvariant())
$mutex = [Threading.Mutex]::new($false,"use-skills-$lockKey")
$locked = $false
try {
    try { $locked = $mutex.WaitOne(0) }
    catch [Threading.AbandonedMutexException] { $locked = $true }
    if (-not $locked) { throw "Concurrent transaction lock held: $Target" }
    foreach ($dir in @($agentsDir,$destRoot,$txRoot,$backups)) {
        Assert-Physical $dir
        if ([IO.File]::Exists($dir)) { throw "Expected a directory: $dir" }
    }
    Assert-Physical $ledger
    if ([IO.Directory]::Exists($ledger)) { throw "Expected ledger file: $ledger" }
    $journals = @(Get-Transactions)
    $pending = @($journals | Where-Object { $_.phase -notin 'committed','rolled_back' })
    if ($Recover -or $Rollback) {
        if ($Recover) {
            if (-not $pending.Count) { Write-Output 'No interrupted transaction.'; return }
            $matchesTx = $pending
        } else {
            if ($Rollback -cnotmatch $txPattern) { throw "Invalid transaction ID: $Rollback" }
            $matchesTx = @($journals | Where-Object { $_.tx_id -ceq $Rollback })
            if ($pending.Count -and $pending.tx_id -notcontains $Rollback) { throw 'Run -Recover first.' }
        }
        if ($matchesTx.Count -ne 1) { throw 'Unknown or ambiguous transaction. Specify a single -Rollback ID.' }
        $j = $matchesTx[0]
        if ($dry -or $PSCmdlet.ShouldProcess($Target,"Roll back $($j.tx_id)")) {
            Undo-Transaction (Join-Path $txRoot $j.tx_id) $j $dry
        }
        return
    }
    if ($pending.Count) { throw "Interrupted transaction $($pending.tx_id -join ', '). Run -Recover first." }

    if ($Backup) {
        if (-not [IO.Directory]::Exists($agentsDir)) { throw "Missing $agentsDir" }
        $hash = Get-PathHash $agentsDir
        $snapshot = Join-Path $backups $txId
        $copy = Join-Path $snapshot '.agents'
        Write-Output "BACKUP $agentsDir -> $snapshot ($hash)"
        if ($dry -or -not $PSCmdlet.ShouldProcess($snapshot,'Back up .agents')) { return }
        [void][IO.Directory]::CreateDirectory($snapshot)
        Copy-Item -LiteralPath $agentsDir -Destination $copy -Recurse -Force -Confirm:$false
        Assert-DirectoryHashParity $agentsDir $copy $hash
        [IO.File]::WriteAllText((Join-Path $snapshot 'tree.sha256'),$hash,$utf8)
        return
    }

    $restoreSource = $null
    $ledgerText = $null
    if ($Restore) {
        $snapshot = Get-PhysicalPath $Restore
        if (-not [IO.Path]::GetDirectoryName($snapshot).Equals($backups,$comparison)) {
            throw "Expected a project backup under $backups"
        }
        $restoreSource = Join-Path $snapshot '.agents'
        $record = Join-Path $snapshot 'tree.sha256'
        Assert-Physical $record
        $hash = Get-PathHash $restoreSource
        if (-not [IO.Directory]::Exists($restoreSource) -or $hash -ne [IO.File]::ReadAllText($record,$utf8)) {
            throw "Invalid backup or SHA-256 mismatch: $snapshot"
        }
        $changes = @(New-Change '.agents' (Get-PathHash $agentsDir) $hash)
        Write-Output "BACKUP current .agents + RESTORE $restoreSource -> $agentsDir ($hash)"
    } else {
        $owners = @{}
        $beforeLedger = Get-PathHash $ledger
        Read-Owners
        foreach ($dir in @($destRoot,$SkillsRoot)) {
            if (-not [IO.Directory]::Exists($dir)) { continue }
            foreach ($item in Get-ChildrenSafe $dir) {
                if ($catalog[$item.Name] -and $catalog[$item.Name].skill_name -cne $item.Name) {
                    throw "Case collision: $($item.FullName)"
                }
            }
        }
        if ($Verify) { Test-Installed; return }
        $changes = @(Get-Changes)
        if (-not $changes.Count) {
            # Allow a second invocation to opt in or backfill missing /.domain-kb/ exclude when builder is active.
            if ($install -and -not $SkipGitExclude -and ($AllowSharedGitExclude -or $AllowParentGitExclude -or $selected.Contains('domain-skill-builder'))) {
                if ($dry -or $PSCmdlet.ShouldProcess($Target,'Sync Git exclude')) {
                    Sync-GitLocalExclude $dry
                }
            } else { Write-Output 'No changes. Git and ledger untouched.' }
            return
        }
        $ledgerText = Get-LedgerText
        $changes += New-Change 'installed-skills.json' $beforeLedger (Get-BytesHash $utf8.GetBytes($ledgerText))
        Write-Output "WRITE $ledger"
    }
    Write-Output "TRANSACTION $txId under $txDir (stage, verify, backup, swap, journal.json)"
    if ($dry) {
        if ($install) { Sync-GitLocalExclude $true }
        return
    }
    if (-not $PSCmdlet.ShouldProcess($Target,"Commit transaction $txId")) { return }
    Invoke-Transaction $txDir $changes $ledgerText
    if ($install) {
        try { Sync-GitLocalExclude $false }
        catch { Write-Warning "Skills committed. Git exclusion unavailable: $_" }
    }
} finally {
    if ($locked) { $mutex.ReleaseMutex() }
    $mutex.Dispose()
}
