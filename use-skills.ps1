[CmdletBinding(SupportsShouldProcess = $true)]
param(
    [string]$Preset,
    [string[]]$Skills,
    [string]$Target,
    [switch]$Global,
    [switch]$Link,
    [switch]$Force,
    [Alias("NoGitIsolation", "SkipGitIgnore")]
    [switch]$SkipGitExclude,
    [Alias("DryRun")]
    [switch]$Preview,
    [switch]$List
)

$ErrorActionPreference = "Stop"

$ScriptRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$SkillsRoot = Join-Path $ScriptRoot "skills"

if (-not (Test-Path -LiteralPath $SkillsRoot -PathType Container)) {
    Write-Error "Skills directory not found: $SkillsRoot"
    exit 1
}

$AllSkillDirs = Get-ChildItem -LiteralPath $SkillsRoot -Directory | Where-Object { Test-Path -LiteralPath (Join-Path $_.FullName "SKILL.md") -PathType Leaf } | Sort-Object Name
$AllSkillNames = @()
foreach ($d in $AllSkillDirs) {
    $AllSkillNames += $d.Name
}

$Presets = [ordered]@{
    "bootstrap" = @("folder-scaffold-organizer", "token-budget-guard", "git-branch-hygiene")
    "study"     = @("first-principles-tutor", "exam-and-lab-strategist")
    "research"  = @("paper-dissector-reproducer", "sota-radar-researcher", "academic-report-and-paper-writer", "humanizer")
    "dl"        = @("scientific-dl-experiment-rigor", "paper-dissector-reproducer", "sota-radar-researcher", "git-branch-hygiene", "token-budget-guard")
    "embedded"  = @("embedded-bringup", "sim-to-real-edge-ai", "plan-first-debugger", "academic-report-and-paper-writer", "git-branch-hygiene", "token-budget-guard")
    "fpga-ai"   = @("rtl-systemverilog-mentor", "sim-to-real-edge-ai", "scientific-dl-experiment-rigor", "exam-and-lab-strategist", "token-budget-guard")
    "explore"   = @("world-explorer-mental-models", "sota-radar-researcher", "first-principles-tutor")
    "meta"      = @("skill-architect", "folder-scaffold-organizer", "token-budget-guard", "plan-first-debugger", "git-branch-hygiene")
    "office" = @("pdf", "docx", "pptx", "xlsx")
    "report" = @("technical-writing", "academic-report-and-paper-writer", "internal-comms", "docx", "pdf")
    "analytics" = @("analytics-data-analysis", "xlsx", "pptx")
    "all"       = $AllSkillNames
}

function Test-EntryExists {
    param([string]$EntryPath)
    return $null -ne (Get-Item -LiteralPath $EntryPath -Force -ErrorAction SilentlyContinue)
}

function Remove-SkillEntry {
    param([string]$EntryPath)
    $item = Get-Item -LiteralPath $EntryPath -Force -ErrorAction SilentlyContinue
    if ($null -eq $item) { return }
    if (($item.Attributes -band [System.IO.FileAttributes]::ReparsePoint) -ne 0) {
        [System.IO.Directory]::Delete($EntryPath)
    } else {
        Remove-Item -LiteralPath $EntryPath -Recurse -Force
    }
}

function Get-NormalizedPath {
    param([string]$PathValue)
    return [System.IO.Path]::GetFullPath($PathValue).TrimEnd('\', '/')
}

function Invoke-GitQuiet {
    param([string]$WorkingDir, [string[]]$GitArgs)
    $prev = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    try {
        $output = & git -C $WorkingDir @GitArgs 2>&1
        $code = $LASTEXITCODE
    } finally {
        $ErrorActionPreference = $prev
    }
    $lines = @()
    if ($null -ne $output) {
        foreach ($item in $output) {
            $lines += $item.ToString()
        }
    }
    return @{
        ExitCode = $code
        Lines    = $lines
        Text     = ($lines -join "`n").Trim()
    }
}

function Test-IsTrackedInSet {
    param([string]$LsPath, [System.Collections.Generic.HashSet[string]]$TrackedSet)
    $normLs = ($LsPath -replace '\\', '/').TrimEnd('/')
    foreach ($tp in $TrackedSet) {
        if ($tp -ieq $normLs -or $tp.StartsWith("$normLs/", [System.StringComparison]::OrdinalIgnoreCase)) {
            return $true
        }
    }
    return $false
}

function Sync-GitLocalExclude {
    param(
        [string]$TargetWorkspace,
        [bool]$DryRun,
        [bool]$PreviewMode,
        [bool]$SkipIsolation,
        [System.Management.Automation.PSCmdlet]$Cmdlet
    )

    if ($SkipIsolation) {
        Write-Host "[GIT] Skipped local Git exclude isolation (-SkipGitExclude)." -ForegroundColor Yellow
        return
    }

    $gitCmd = Get-Command git -ErrorAction SilentlyContinue
    if ($null -eq $gitCmd) {
        Write-Host "[GIT] git CLI not found; skipping local Git exclude isolation." -ForegroundColor Yellow
        return
    }

    $normTarget = Get-NormalizedPath -PathValue $TargetWorkspace
    $probeDir = $normTarget
    while ($probeDir -and (-not (Test-Path -LiteralPath $probeDir -PathType Container))) {
        $parentDir = Split-Path -Parent $probeDir
        if ($parentDir -eq $probeDir) { $probeDir = $null; break }
        $probeDir = $parentDir
    }
    if (-not $probeDir) {
        Write-Host "[GIT] Target directory does not exist on disk yet; skipping Git isolation." -ForegroundColor Yellow
        return
    }

    $inTree = Invoke-GitQuiet -WorkingDir $probeDir -GitArgs @("rev-parse", "--is-inside-work-tree")
    if ($inTree.ExitCode -ne 0 -or $inTree.Text -ne "true") {
        Write-Host "[GIT] Not inside a Git working tree; skipping local Git exclude isolation." -ForegroundColor DarkGray
        return
    }

    $topRes = Invoke-GitQuiet -WorkingDir $probeDir -GitArgs @("rev-parse", "--show-toplevel")
    if ($topRes.ExitCode -ne 0 -or [string]::IsNullOrWhiteSpace($topRes.Text)) {
        Write-Warning "[GIT] Could not resolve Git repository root; skipping local exclude isolation."
        return
    }
    $gitTopLevel = Get-NormalizedPath -PathValue ($topRes.Lines[0].Trim() -replace '/', '\')

    $exRes = Invoke-GitQuiet -WorkingDir $probeDir -GitArgs @("rev-parse", "--git-path", "info/exclude")
    if ($exRes.ExitCode -ne 0 -or [string]::IsNullOrWhiteSpace($exRes.Text)) {
        Write-Warning "[GIT] Could not resolve info/exclude path via git rev-parse --git-path."
        return
    }
    $rawExclude = $exRes.Lines[0].Trim() -replace '/', '\'
    if ([System.IO.Path]::IsPathRooted($rawExclude)) {
        $excludeFile = [System.IO.Path]::GetFullPath($rawExclude)
    } else {
        $excludeFile = [System.IO.Path]::GetFullPath((Join-Path $probeDir $rawExclude))
    }

    $baseItems = @(
        @{ Name = ".agent";           IsDir = $true }
        @{ Name = ".agents";          IsDir = $true }
        @{ Name = "AGENTS.md";        IsDir = $false }
        @{ Name = "PROJECT_STATE.md"; IsDir = $false }
        @{ Name = "progress.md";      IsDir = $false }
        @{ Name = "skills-lock.json"; IsDir = $false }
        @{ Name = "use-skills.ps1";   IsDir = $false }
    )

    $candidates = New-Object System.Collections.Generic.List[hashtable]
    foreach ($it in $baseItems) {
        $n = $it.Name
        if ($it.IsDir) {
            $candidates.Add(@{
                Rule    = "/$n/"
                Probe   = "$n/"
                LsPath  = $n
                Aliases = @("/$n/", "/$n", "$n/", "$n")
            })
        } else {
            $candidates.Add(@{
                Rule    = "/$n"
                Probe   = $n
                LsPath  = $n
                Aliases = @("/$n", $n)
            })
        }
    }

    if ($normTarget.StartsWith("$gitTopLevel\", [System.StringComparison]::OrdinalIgnoreCase)) {
        $relPrefix = ($normTarget.Substring($gitTopLevel.Length).TrimStart('\', '/') -replace '\\', '/')
        if ($relPrefix -ne "") {
            foreach ($it in $baseItems) {
                $n = $it.Name
                $sub = "$relPrefix/$n"
                if ($it.IsDir) {
                    $candidates.Add(@{
                        Rule    = "/$sub/"
                        Probe   = "$sub/"
                        LsPath  = $sub
                        Aliases = @("/$sub/", "/$sub", "$sub/", "$sub", "$n/", $n)
                    })
                } else {
                    $candidates.Add(@{
                        Rule    = "/$sub"
                        Probe   = $sub
                        LsPath  = $sub
                        Aliases = @("/$sub", $sub, $n)
                    })
                }
            }
        }
    }

    $utf8NoBom = New-Object System.Text.UTF8Encoding($false)
    $existingContent = ""
    $existingLines = @()
    if (Test-Path -LiteralPath $excludeFile -PathType Leaf) {
        $existingContent = [System.IO.File]::ReadAllText($excludeFile, $utf8NoBom)
        $existingLines = $existingContent -split "`r?`n"
    }

    $activeRules = New-Object 'System.Collections.Generic.HashSet[string]' ([System.StringComparer]::Ordinal)
    foreach ($ln in $existingLines) {
        $tr = $ln.Trim()
        if ($tr -eq "" -or $tr.StartsWith("#")) { continue }
        [void]$activeRules.Add($tr)
    }

    $toAdd = New-Object System.Collections.Generic.List[string]
    foreach ($cand in $candidates) {
        $alreadyCovered = $false
        foreach ($alias in $cand.Aliases) {
            if ($activeRules.Contains($alias)) {
                $alreadyCovered = $true
                break
            }
        }
        if (-not $alreadyCovered -and (-not $toAdd.Contains($cand.Rule))) {
            $toAdd.Add($cand.Rule)
        }
    }

    # Check tracked files in Git index without ever auto-untracking
    $lsPaths = @()
    foreach ($cand in $candidates) { $lsPaths += $cand.LsPath }
    $trackedRes = Invoke-GitQuiet -WorkingDir $gitTopLevel -GitArgs (@("ls-files", "--") + $lsPaths)
    $trackedSet = New-Object 'System.Collections.Generic.HashSet[string]' ([System.StringComparer]::OrdinalIgnoreCase)
    if ($trackedRes.ExitCode -eq 0) {
        foreach ($tl in $trackedRes.Lines) {
            $trimmedTl = $tl.Trim()
            if ($trimmedTl -ne "") {
                [void]$trackedSet.Add(($trimmedTl -replace '\\', '/'))
            }
        }
    }
    if ($trackedSet.Count -gt 0) {
        $trackedList = ($trackedSet | Sort-Object) -join ", "
        Write-Warning "[GIT] Tracked AI tooling file(s) detected in Git index ($trackedList). Git exclude applies only to untracked files; leaving index unchanged."
    }

    if ($DryRun) {
        if ($toAdd.Count -eq 0) {
            Write-Host "[PREVIEW] [GIT] Local isolation rules already present in '$excludeFile' (0 additions)." -ForegroundColor Cyan
        } elseif ($PreviewMode) {
            Write-Host "[PREVIEW] [GIT] Would append $($toAdd.Count) rule(s) to '$excludeFile': $($toAdd -join ', ')" -ForegroundColor Green
        } else {
            [void]$Cmdlet.ShouldProcess($excludeFile, "Append local AI isolation rules ($($toAdd -join ', '))")
        }
        return
    }

    if ($toAdd.Count -gt 0) {
        if (-not $Cmdlet.ShouldProcess($excludeFile, "Append $($toAdd.Count) local AI isolation rule(s)")) {
            return
        }
        $excludeDir = Split-Path -Parent $excludeFile
        if (-not (Test-Path -LiteralPath $excludeDir -PathType Container)) {
            New-Item -ItemType Directory -Path $excludeDir -Force | Out-Null
        }

        $nl = "`n"
        if ($existingContent.Contains("`r`n")) {
            $nl = "`r`n"
        }
        $headerLine = "# Antigravity local AI workspace isolation (managed by use-skills.ps1)"
        $appendParts = New-Object System.Collections.Generic.List[string]
        if (-not $existingContent.Contains($headerLine)) {
            $appendParts.Add($headerLine)
        }
        foreach ($r in $toAdd) {
            $appendParts.Add($r)
        }

        $prefix = $existingContent
        if ($prefix -ne "" -and (-not $prefix.EndsWith("`n")) -and (-not $prefix.EndsWith("`r"))) {
            $prefix += $nl
        }
        $newContent = $prefix + ($appendParts -join $nl) + $nl
        [System.IO.File]::WriteAllText($excludeFile, $newContent, $utf8NoBom)
        Write-Host "[GIT] Updated '$excludeFile' (+$($toAdd.Count): $($toAdd -join ', '))." -ForegroundColor Green
    } else {
        Write-Host "[GIT] All local isolation rules already present in '$excludeFile' (0 duplicates added)." -ForegroundColor Cyan
    }

    # Verify rules via git check-ignore and git status
    foreach ($cand in $candidates) {
        $isTracked = Test-IsTrackedInSet -LsPath $cand.LsPath -TrackedSet $trackedSet
        if ($isTracked) {
            $ciRes = Invoke-GitQuiet -WorkingDir $gitTopLevel -GitArgs @("check-ignore", "--no-index", "-q", "--", $cand.Probe)
        } else {
            $ciRes = Invoke-GitQuiet -WorkingDir $gitTopLevel -GitArgs @("check-ignore", "-q", "--", $cand.Probe)
        }
        if ($ciRes.ExitCode -ne 0) {
            Write-Warning "[GIT] Verification check-ignore failed for '$($cand.Probe)' in '$gitTopLevel'."
        }
    }

    $stRes = Invoke-GitQuiet -WorkingDir $gitTopLevel -GitArgs @("status", "--porcelain=v1", "--untracked-files=all")
    if ($stRes.ExitCode -eq 0) {
        $leaks = @()
        foreach ($stLine in $stRes.Lines) {
            if ($stLine -match '^\?\?\s+(.+)$') {
                $uPath = ($Matches[1].Trim().Trim('"') -replace '\\', '/')
                foreach ($cand in $candidates) {
                    $cNorm = ($cand.LsPath -replace '\\', '/').TrimEnd('/')
                    if ($uPath -ieq $cNorm -or $uPath.StartsWith("$cNorm/", [System.StringComparison]::OrdinalIgnoreCase)) {
                        $leaks += $uPath
                        break
                    }
                }
            }
        }
        if ($leaks.Count -gt 0) {
            Write-Error "[GIT] Local isolation check failed; untracked AI path(s) still visible to git status: $($leaks -join ', ')"
            exit 1
        }
        Write-Host "[GIT] Verified via git check-ignore and git status (0 untracked AI tooling leaks)." -ForegroundColor Cyan
    }
}

function Assert-DirectoryHashParity {
    param([string]$SourceDir, [string]$StageDir)
    $srcNorm = Get-NormalizedPath -PathValue $SourceDir
    $stgNorm = Get-NormalizedPath -PathValue $StageDir
    $srcFiles = Get-ChildItem -LiteralPath $srcNorm -Recurse -File | Sort-Object FullName
    $stgFiles = Get-ChildItem -LiteralPath $stgNorm -Recurse -File | Sort-Object FullName
    if ($srcFiles.Count -eq 0) {
        throw "Source skill directory contains no files: $srcNorm"
    }
    if ($srcFiles.Count -ne $stgFiles.Count) {
        throw "Staged file count mismatch ($($stgFiles.Count) vs $($srcFiles.Count)) for '$stgNorm'."
    }
    for ($i = 0; $i -lt $srcFiles.Count; $i++) {
        $relSrc = $srcFiles[$i].FullName.Substring($srcNorm.Length).TrimStart('\', '/')
        $relStg = $stgFiles[$i].FullName.Substring($stgNorm.Length).TrimStart('\', '/')
        if ($relSrc -ine $relStg) {
            throw "Staged relative path mismatch: '$relStg' vs '$relSrc'."
        }
        $hSrc = (Get-FileHash -LiteralPath $srcFiles[$i].FullName -Algorithm SHA256).Hash
        $hStg = (Get-FileHash -LiteralPath $stgFiles[$i].FullName -Algorithm SHA256).Hash
        if ($hSrc -ine $hStg) {
            throw "SHA-256 hash mismatch on staged file '$relSrc'."
        }
    }
}

function Get-SkillSummary {
    param([string]$SkillDir)
    $skillMd = Join-Path $SkillDir "SKILL.md"
    if (-not (Test-Path -LiteralPath $skillMd -PathType Leaf)) {
        return "(Missing SKILL.md)"
    }
    $lines = Get-Content -LiteralPath $skillMd -Encoding UTF8 -TotalCount 25
    $inDesc = $false
    $descParts = @()
    foreach ($line in $lines) {
        if ($line -match '^description:\s*(.*)$') {
            $inDesc = $true
            $val = $Matches[1].Trim()
            if ($val -ne ">-" -and $val -ne "|" -and $val -ne "") {
                $descParts += $val
                $inDesc = $false
            }
            continue
        }
        if ($inDesc) {
            if ($line -match '^---' -or $line -match '^[a-zA-Z0-9_-]+:') {
                break
            }
            $trimmed = $line.Trim()
            if ($trimmed -ne "") {
                $descParts += $trimmed
            }
        }
    }
    $summary = ($descParts -join " ").Trim()
    if (($summary.Length -ge 2) -and (
        ($summary.StartsWith('"') -and $summary.EndsWith('"')) -or
        ($summary.StartsWith("'") -and $summary.EndsWith("'"))
    )) {
        $quoteChar = $summary[0]
        $summary = $summary.Substring(1, $summary.Length - 2)
        if ($quoteChar -eq '"') {
            $summary = $summary -replace '\\"', '"'
        } else {
            $summary = $summary -replace "''", "'"
        }
    }
    if ($summary.Length -gt 115) {
        return $summary.Substring(0, 112) + "..."
    }
    return $summary
}

if ($List) {
    Write-Host "=== AVAILABLE SKILLS ($($AllSkillNames.Count)) in $SkillsRoot ===" -ForegroundColor Cyan
    foreach ($name in $AllSkillNames) {
        $dir = Join-Path $SkillsRoot $name
        $desc = Get-SkillSummary -SkillDir $dir
        Write-Host ("  - {0,-34} {1}" -f $name, $desc)
    }
    Write-Host ""
    Write-Host "=== AVAILABLE PRESETS ($($Presets.Count)) ===" -ForegroundColor Cyan
    foreach ($key in $Presets.Keys) {
        $listText = $Presets[$key] -join ", "
        Write-Host ("  - {0,-10} : {1}" -f $key, $listText)
    }
    exit 0
}

if (-not $Target -and -not $Global) {
    Write-Host "Usage (Windows PowerShell 5.1 / PowerShell 7+):" -ForegroundColor Yellow
    Write-Host "  List skills & presets:"
    Write-Host "    powershell -NoProfile -ExecutionPolicy Bypass -File .\use-skills.ps1 -List"
    Write-Host "  Preview installation + Git Local Isolation without making changes (-Preview or -WhatIf):"
    Write-Host "    powershell -NoProfile -ExecutionPolicy Bypass -File .\use-skills.ps1 -Preset fpga-ai -Target `"<Path\To\Project>`" -Preview"
    Write-Host "  Copy a preset into a project (auto-isolates local AI tools in .git/info/exclude; add -SkipGitExclude to opt out):"
    Write-Host "    powershell -NoProfile -ExecutionPolicy Bypass -File .\use-skills.ps1 -Preset fpga-ai -Target `"<Path\To\Project>`""
    Write-Host "  Copy specific skills into a project:"
    Write-Host "    powershell -NoProfile -ExecutionPolicy Bypass -File .\use-skills.ps1 -Skills first-principles-tutor,embedded-bringup -Target `"<Path\To\Project>`""
    Write-Host "  Install globally (add -Link for NTFS junction, -Force to replace with staged SHA-256 + rollback safety):"
    Write-Host "    powershell -NoProfile -ExecutionPolicy Bypass -File .\use-skills.ps1 -Preset all -Global -Link"
    exit 1
}

if ($Target -and $Global) {
    Write-Error "Specify either -Target or -Global, not both."
    exit 1
}

$Selected = New-Object System.Collections.Generic.List[string]

if ($Preset) {
    $presetKey = $Preset.ToLowerInvariant()
    if (-not $Presets.Contains($presetKey)) {
        $validKeys = $Presets.Keys -join ", "
        Write-Error "Unknown preset '$Preset'. Valid presets: $validKeys"
        exit 1
    }
    foreach ($s in $Presets[$presetKey]) {
        if (-not $Selected.Contains($s)) {
            $Selected.Add($s)
        }
    }
}

if ($Skills) {
    foreach ($raw in $Skills) {
        $parts = $raw -split ","
        foreach ($p in $parts) {
            $trimmed = $p.Trim()
            if ($trimmed -eq "") { continue }
            if ($AllSkillNames -notcontains $trimmed) {
                Write-Error "Unknown skill '$trimmed'. Run with -List to see available skills."
                exit 1
            }
            if (-not $Selected.Contains($trimmed)) {
                $Selected.Add($trimmed)
            }
        }
    }
}

if ($Selected.Count -eq 0) {
    Write-Error "No skills selected. Provide -Preset <name> and/or -Skills <name1,name2>."
    exit 1
}

# Validate every source skill upfront before modifying anything
foreach ($skillName in $Selected) {
    $srcPath = Join-Path $SkillsRoot $skillName
    $srcSkillMd = Join-Path $srcPath "SKILL.md"
    if (-not (Test-Path -LiteralPath $srcPath -PathType Container)) {
        Write-Error "Source skill folder missing: $srcPath"
        exit 1
    }
    if (-not (Test-Path -LiteralPath $srcSkillMd -PathType Leaf)) {
        Write-Error "Source skill is missing SKILL.md: $srcSkillMd"
        exit 1
    }
    if ((Get-Item -LiteralPath $srcSkillMd).Length -le 0) {
        Write-Error "Source SKILL.md is empty: $srcSkillMd"
        exit 1
    }
}

$normScriptRoot = Get-NormalizedPath -PathValue $ScriptRoot
$normSkillsRoot = Get-NormalizedPath -PathValue $SkillsRoot

if ($Global) {
    if ([string]::IsNullOrWhiteSpace($env:USERPROFILE)) {
        Write-Error "USERPROFILE environment variable is not set."
        exit 1
    }
    $DestRoot = Join-Path $env:USERPROFILE ".gemini\config\skills"
} else {
    if ([string]::IsNullOrWhiteSpace($Target)) {
        Write-Error "Target path cannot be empty."
        exit 1
    }
    if (Test-Path -LiteralPath $Target -PathType Leaf) {
        Write-Error "Target path points to an existing file, expected a directory: $Target"
        exit 1
    }
    $normTarget = Get-NormalizedPath -PathValue $Target
    $rootAnchor = [System.IO.Path]::GetPathRoot($normTarget)
    if ($rootAnchor -and (-not (Test-Path -LiteralPath $rootAnchor))) {
        Write-Error "Target drive or root path does not exist: $rootAnchor"
        exit 1
    }
    if ($normTarget -ieq $normSkillsRoot -or
        $normTarget.StartsWith("$normSkillsRoot\", [System.StringComparison]::OrdinalIgnoreCase)) {
        Write-Error "Refusing self-targeted install inside the source skills directory: $normTarget"
        exit 1
    }
    if ($normTarget -ieq $normScriptRoot) {
        if (-not $Link) {
            Write-Error "Refusing duplicate copy install inside the skills repository '$normTarget'. Keep skills\ as the single source of truth and configure .agents\skills.json for Antigravity (or pass -Link only if an external tool explicitly needs NTFS Junctions)."
            exit 1
        }
    }
    $DestRoot = Join-Path $normTarget ".agents\skills"
}

$normDestRoot = Get-NormalizedPath -PathValue $DestRoot
if ($normDestRoot -ieq $normSkillsRoot -or
    $normDestRoot.StartsWith("$normSkillsRoot\", [System.StringComparison]::OrdinalIgnoreCase)) {
    Write-Error "Destination cannot reside inside the source skills directory: $normDestRoot"
    exit 1
}

$IsDryRun = $Preview.IsPresent -or ([bool]$WhatIfPreference)
$modeVerb = "COPY"
$modeLabel = "Copy (SHA-256 staged)"
if ($Link) {
    $modeVerb = "LINK"
    $modeLabel = "Junction (-Link)"
}

if ($IsDryRun) {
    Write-Host "[PREVIEW] Destination: $DestRoot (dry run - no changes will be written)" -ForegroundColor Cyan
} else {
    if (-not (Test-Path -LiteralPath $DestRoot -PathType Container)) {
        New-Item -ItemType Directory -Path $DestRoot -Force | Out-Null
    }
    Write-Host "Destination: $DestRoot" -ForegroundColor Cyan
}
Write-Host "Mode: $modeLabel | Skills selected: $($Selected.Count)" -ForegroundColor Cyan

foreach ($skillName in $Selected) {
    $srcPath = Join-Path $SkillsRoot $skillName
    $destPath = Join-Path $DestRoot $skillName
    $normSrc = Get-NormalizedPath -PathValue $srcPath
    $normDest = Get-NormalizedPath -PathValue $destPath

    if ($normSrc -ieq $normDest) {
        Write-Error "Source and destination resolve to the same path: $normSrc"
        exit 1
    }

    $exists = Test-EntryExists -EntryPath $destPath

    if ($IsDryRun) {
        if ($exists -and (-not $Force)) {
            Write-Host "  [WOULD SKIP] $skillName already exists at destination (use -Force to replace)" -ForegroundColor Yellow
        } elseif ($exists -and $Force) {
            if ($Preview) {
                Write-Host "  [WOULD REPLACE/$modeVerb] $skillName -> $destPath (staged SHA-256 + rollback)" -ForegroundColor Magenta
            } else {
                [void]$PSCmdlet.ShouldProcess($destPath, "REPLACE/$modeVerb $skillName")
            }
        } else {
            if ($Preview) {
                Write-Host "  [WOULD $modeVerb] $skillName -> $destPath" -ForegroundColor Green
            } else {
                [void]$PSCmdlet.ShouldProcess($destPath, "$modeVerb $skillName")
            }
        }
        continue
    }

    if ($exists -and (-not $Force)) {
        Write-Host "  [SKIP] $skillName already exists at destination (use -Force to replace)" -ForegroundColor Yellow
        continue
    }

    $actionName = if ($exists) { "REPLACE/$modeVerb" } else { $modeVerb }
    if (-not $PSCmdlet.ShouldProcess($destPath, "$actionName $skillName")) {
        continue
    }

    $guidPart = [guid]::NewGuid().ToString("N").Substring(0, 8)
    $backupPath = $null
    $stagePath = $null

    if ($Link) {
        if ($exists) {
            $backupPath = "$destPath.__bak_$guidPart"
            try {
                [System.IO.Directory]::Move($destPath, $backupPath)
            } catch {
                Write-Error "Failed to back up existing '$skillName' at '$destPath': $($_.Exception.Message)"
                exit 1
            }
        }
        try {
            New-Item -ItemType Junction -Path $normDest -Target $normSrc -ErrorAction Stop | Out-Null
            if (-not (Test-Path -LiteralPath (Join-Path $normDest "SKILL.md") -PathType Leaf)) {
                throw "Post-link verification failed: SKILL.md unreadable at '$normDest'."
            }
            Write-Host "  [LINK] $skillName -> $destPath" -ForegroundColor Green
            if ($backupPath -and (Test-EntryExists -EntryPath $backupPath)) {
                Remove-SkillEntry -EntryPath $backupPath
            }
        } catch {
            $installErr = $_.Exception.Message
            if (Test-EntryExists -EntryPath $destPath) {
                try { Remove-SkillEntry -EntryPath $destPath } catch { Write-Warning "Failed cleaning partial link '$destPath': $($_.Exception.Message)" }
            }
            if ($backupPath -and (Test-EntryExists -EntryPath $backupPath)) {
                try {
                    [System.IO.Directory]::Move($backupPath, $destPath)
                    Write-Warning "[ROLLBACK] Restored previous '$skillName' at '$destPath' after error: $installErr"
                } catch {
                    Write-Error "Install failed ('$installErr') AND rollback failed from '$backupPath': $($_.Exception.Message)"
                    exit 1
                }
            }
            Write-Error "Install failed for '$skillName': $installErr"
            exit 1
        }
    } else {
        # Same-volume staging + per-file SHA-256 verification BEFORE touching existing destination
        $stagePath = "$destPath.__stage_$guidPart"
        try {
            Copy-Item -LiteralPath $normSrc -Destination $stagePath -Recurse -Force -ErrorAction Stop
            Assert-DirectoryHashParity -SourceDir $normSrc -StageDir $stagePath

            if ($exists) {
                $backupPath = "$destPath.__bak_$guidPart"
                [System.IO.Directory]::Move($destPath, $backupPath)
            }
            [System.IO.Directory]::Move($stagePath, $normDest)
            if ($backupPath -and (Test-EntryExists -EntryPath $backupPath)) {
                Remove-SkillEntry -EntryPath $backupPath
            }
            Write-Host "  [COPY] $skillName -> $destPath" -ForegroundColor Green
        } catch {
            $installErr = $_.Exception.Message
            if ($stagePath -and (Test-EntryExists -EntryPath $stagePath)) {
                try { Remove-SkillEntry -EntryPath $stagePath } catch { Write-Warning "Failed cleaning staging '$stagePath': $($_.Exception.Message)" }
            }
            if ($backupPath -and (Test-EntryExists -EntryPath $backupPath)) {
                if (Test-EntryExists -EntryPath $destPath) {
                    try { Remove-SkillEntry -EntryPath $destPath } catch {}
                }
                try {
                    [System.IO.Directory]::Move($backupPath, $destPath)
                    Write-Warning "[ROLLBACK] Restored previous '$skillName' at '$destPath' after error: $installErr"
                } catch {
                    Write-Error "Install failed ('$installErr') AND rollback failed from '$backupPath': $($_.Exception.Message)"
                    exit 1
                }
            } elseif ($exists -and (Test-EntryExists -EntryPath $destPath)) {
                Write-Warning "[ROLLBACK] Preserved existing '$skillName' intact at '$destPath' after staging error: $installErr"
            }
            Write-Error "Install failed for '$skillName': $installErr"
            exit 1
        }
    }
}

if (-not $Global) {
    Sync-GitLocalExclude -TargetWorkspace $Target -DryRun $IsDryRun -PreviewMode $Preview.IsPresent -SkipIsolation $SkipGitExclude.IsPresent -Cmdlet $PSCmdlet
}

Write-Host "Done." -ForegroundColor Cyan
exit 0
