#requires -Version 5.1
<#
.SYNOPSIS
Menu tương tác tiếng Việt cho Personal AI Skills Library V5.1.1-Hardened.
.DESCRIPTION
Tái sử dụng hoàn toàn tools\use-skills.ps1. Không cài global, không yêu cầu quyền Admin,
không thay đổi ExecutionPolicy hệ thống. Luôn chạy -Preview và hỏi xác nhận trước khi ghi.
Hỗ trợ -ScriptedInputs để kiểm thử tự động offline.
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][string]$EnginePath,
    [Parameter(Mandatory=$true)][string]$ManifestPath,
    [Parameter(Mandatory=$true)][string]$SkillsRoot,
    [string[]]$ScriptedInputs = @()
)
$ErrorActionPreference = 'Stop'
$utf8 = [Text.UTF8Encoding]::new($false)
$script:inputIndex = 0
$script:useScripted = ($PSBoundParameters.ContainsKey('ScriptedInputs'))

try {
    [Console]::OutputEncoding = [Text.Encoding]::UTF8
} catch { }

function Read-MenuInput([string]$Prompt) {
    if ($script:useScripted) {
        if ($script:inputIndex -ge $ScriptedInputs.Count) {
            return '0'
        }
        $val = $ScriptedInputs[$script:inputIndex]
        $script:inputIndex++
        Write-Host "${Prompt}${val}"
        return [string]$val
    }
    return [string](Read-Host -Prompt $Prompt)
}

function Read-YesNo([string]$Prompt) {
    $ans = (Read-MenuInput "$Prompt (y/N): ").Trim().ToLowerInvariant()
    return ($ans -eq 'y' -or $ans -eq 'yes' -or $ans -eq 'c' -or $ans -eq 'co')
}

function Read-AgentChoice {
    Write-Host ''
    Write-Host 'Lưu ý: Cả Codex CLI và Antigravity đều dùng chung đường dẫn discovery:' -ForegroundColor Cyan
    Write-Host '  <ProjectDich>\.agents\skills\<ten-skill>\SKILL.md'
    Write-Host 'Chọn agent đích:'
    Write-Host '  1. both (Khuyến nghị — dùng chung cho cả Codex CLI & Antigravity)'
    Write-Host '  2. codex'
    Write-Host '  3. antigravity'
    $c = (Read-MenuInput 'Lựa chọn agent [1-3, mặc định 1]: ').Trim()
    switch ($c) {
        '2' { return 'codex' }
        '3' { return 'antigravity' }
        default { return 'both' }
    }
}

function Test-FullyQualifiedPath([string]$Path) {
    if ([string]::IsNullOrWhiteSpace($Path) -or $Path -match '[\r\n]') { return $false }
    if ([IO.Path]::DirectorySeparatorChar -eq '/') {
        if ($Path -notmatch '^/[^/\r\n]+') { return $false }
    } else {
        $isDrive = ($Path -match '^[A-Za-z]:[\\/]')
        $isUnc = ($Path -match '^\\\\(?![?.](?:[\\/]|$))[^\\/]+[\\/][^\\/]+')
        if (-not ($isDrive -or $isUnc)) { return $false }
    }
    try {
        $full = [IO.Path]::GetFullPath($Path)
        $root = [IO.Path]::GetPathRoot($full)
    } catch {
        return $false
    }
    if (-not $root) { return $false }
    if ($full.TrimEnd('\', '/').Equals($root.TrimEnd('\', '/'), [StringComparison]::OrdinalIgnoreCase)) {
        return $false
    }
    return $true
}

function Read-TargetProject {
    $t = (Read-MenuInput 'Nhập đường dẫn thư mục project đích (tuyệt đối, không chứa ..): ').Trim().Trim('"')
    if ([string]::IsNullOrWhiteSpace($t)) {
        Write-Host 'Đã hủy: chưa nhập đường dẫn project đích.' -ForegroundColor Yellow
        return $null
    }
    if ($t -match '(^|[\\/])\.\.([\\/]|$)') {
        Write-Host 'Từ chối: đường dẫn không được chứa "..".' -ForegroundColor Red
        return $null
    }
    if (-not (Test-FullyQualifiedPath $t)) {
        Write-Host 'Từ chối: phải nhập đường dẫn tuyệt đối đầy đủ (ví dụ D:\DuAn\MyProject).' -ForegroundColor Red
        return $null
    }
    return $t
}

function Get-ManifestData {
    if (-not [IO.File]::Exists($ManifestPath)) {
        throw "Không tìm thấy manifest: $ManifestPath"
    }
    return ([IO.File]::ReadAllText($ManifestPath, $utf8) | ConvertFrom-Json)
}

function Get-FileSha256([string]$FilePath) {
    $stream = [IO.File]::OpenRead($FilePath)
    try {
        $sha = [Security.Cryptography.SHA256]::Create()
        try { return [BitConverter]::ToString($sha.ComputeHash($stream)).Replace('-', '').ToLowerInvariant() }
        finally { $sha.Dispose() }
    } finally {
        $stream.Dispose()
    }
}

function Get-TreeSha256([string]$DirPath) {
    $digests = @{}
    $stack = [Collections.Generic.Stack[object]]::new()
    $stack.Push(@($DirPath, ''))
    while ($stack.Count -gt 0) {
        $frame = $stack.Pop()
        $cur = [string]$frame[0]
        $prefix = [string]$frame[1]
        foreach ($entry in Get-ChildItem -LiteralPath $cur -Force) {
            if ($entry.Attributes -band [IO.FileAttributes]::ReparsePoint) {
                throw "Phát hiện ReparsePoint (symlink/junction): $($entry.FullName)"
            }
            $rel = if ($prefix) { "$prefix/$($entry.Name)" } else { $entry.Name }
            if ($entry.PSIsContainer) {
                $stack.Push(@($entry.FullName, $rel))
            } else {
                $digests[$rel] = Get-FileSha256 $entry.FullName
            }
        }
    }
    [string[]]$keys = @($digests.Keys)
    [Array]::Sort($keys, [StringComparer]::Ordinal)
    $sb = [Text.StringBuilder]::new()
    foreach ($k in $keys) {
        [void]$sb.Append($k).Append(':').Append($digests[$k]).Append([char]10)
    }
    $sha = [Security.Cryptography.SHA256]::Create()
    try { return [BitConverter]::ToString($sha.ComputeHash($utf8.GetBytes($sb.ToString()))).Replace('-', '').ToLowerInvariant() }
    finally { $sha.Dispose() }
}

function Invoke-EngineSafe([hashtable]$EngineArgs) {
    $EngineArgs['ManifestPath'] = $ManifestPath
    $EngineArgs['SkillsRoot'] = $SkillsRoot
    $global:LASTEXITCODE = 0
    try {
        & $EnginePath @EngineArgs | Out-Host
        if ($LASTEXITCODE -ne 0) {
            Write-Host "Lỗi: engine kết thúc với mã lỗi $LASTEXITCODE." -ForegroundColor Red
            return $false
        }
        return $true
    } catch {
        Write-Host "Lỗi: $($_.Exception.Message)" -ForegroundColor Red
        return $false
    }
}

function Show-SkillSelection([object[]]$Skills) {
    $sorted = @($Skills | Sort-Object skill_name)
    for ($i = 0; $i -lt $sorted.Count; $i++) {
        $s = $sorted[$i]
        Write-Host ("  {0,2}. {1} [{2}]" -f ($i + 1), $s.skill_name, $s.category)
    }
    $raw = (Read-MenuInput 'Nhập số thứ tự hoặc tên skill (phân cách bằng dấu phẩy, ví dụ 1,3 hoặc esp32-firmware): ').Trim()
    if (-not $raw) { return @() }
    $picked = @()
    foreach ($tok in ($raw -split ',')) {
        $t = $tok.Trim()
        if (-not $t) { continue }
        $num = 0
        if ([int]::TryParse($t, [ref]$num) -and $num -ge 1 -and $num -le $sorted.Count) {
            $picked += $sorted[$num - 1].skill_name
        } else {
            $picked += $t
        }
    }
    return @($picked | Select-Object -Unique)
}

function Show-PresetSelection([object[]]$Presets) {
    for ($i = 0; $i -lt $Presets.Count; $i++) {
        $p = $Presets[$i]
        $aliasTxt = if ($p.aliases.Count -gt 0) { " (alias: $($p.aliases -join ', '))" } else { '' }
        Write-Host ("  {0,2}. {1}{2} — {3}" -f ($i + 1), $p.canonical_id, $aliasTxt, $p.purpose)
    }
    $raw = (Read-MenuInput 'Nhập số thứ tự hoặc tên preset (hoặc alias / legacy như office, dl): ').Trim()
    if (-not $raw) { return $null }
    $num = 0
    if ([int]::TryParse($raw, [ref]$num) -and $num -ge 1 -and $num -le $Presets.Count) {
        return $Presets[$num - 1].canonical_id
    }
    return $raw
}

function Show-Header {
    Write-Host ''
    Write-Host '============================================================' -ForegroundColor Cyan
    Write-Host '  Personal AI Skills Library V5.1.1-Hardened' -ForegroundColor Cyan
    Write-Host '  Cài theo từng project · Không cài global · Không cần Admin'
    Write-Host '============================================================' -ForegroundColor Cyan
    Write-Host '  1. Xem toàn bộ skills'
    Write-Host '  2. Tìm kiếm skill'
    Write-Host '  3. Xem thông tin chi tiết skill'
    Write-Host '  4. Xem danh sách preset'
    Write-Host '  5. Cài skill vào project'
    Write-Host '  6. Cài preset vào project'
    Write-Host '  7. Xem trước thay đổi (-Preview)'
    Write-Host '  8. Kiểm tra skill đã cài'
    Write-Host '  9. Gỡ skill'
    Write-Host ' 10. Backup và Restore / Rollback'
    Write-Host ' 11. Kiểm tra tính toàn vẹn thư viện (SHA-256 theo manifest)'
    Write-Host ' 12. Hướng dẫn sử dụng'
    Write-Host ' 13. Nâng cấp skill đã cài (-Upgrade)'
    Write-Host '  0. Thoát'
    Write-Host '------------------------------------------------------------'
}

while ($true) {
    Show-Header
    $choice = (Read-MenuInput 'Chọn chức năng [0-13]: ').Trim()
    switch ($choice) {
        '0' {
            Write-Host 'Thoát menu. Tạm biệt!'
            exit 0
        }
        '1' {
            Write-Host "`n--- DANH SÁCH TOÀN BỘ SKILLS ---" -ForegroundColor Green
            [void](Invoke-EngineSafe @{ List = $true })
        }
        '2' {
            $kw = (Read-MenuInput 'Nhập từ khóa tìm kiếm: ').Trim()
            if ($kw) {
                Write-Host "`n--- KẾT QUẢ TÌM KIẾM '$kw' ---" -ForegroundColor Green
                [void](Invoke-EngineSafe @{ Search = $kw })
            }
        }
        '3' {
            $m = Get-ManifestData
            $name = (Read-MenuInput 'Nhập tên skill (ví dụ token-budget-guard): ').Trim()
            if (-not $name) { break }
            $entry = $m.skills | Where-Object { $_.skill_name -eq $name } | Select-Object -First 1
            if ($entry) {
                Write-Host "`n--- THÔNG TIN TỪ MANIFEST ---" -ForegroundColor Green
                Write-Host "Tên: $($entry.skill_name)"
                Write-Host "Danh mục: $($entry.category) | Version: $($entry.version) | License: $($entry.license)"
                Write-Host "Phát hành: $($entry.verification_evidence.release_version) | Triển khai: $($entry.verification_evidence.implementation_version) | Xác minh gần nhất: $($entry.verification_evidence.last_verified_version)"
                Write-Host "Mô tả: $($entry.description)"
                Write-Host "Phụ thuộc: $(($entry.dependencies -join ', '))"
                Write-Host "Tương thích: codex=$($entry.agent_compatibility.codex), antigravity=$($entry.agent_compatibility.antigravity)"
                Write-Host "Offline: $($entry.offline_capability) | Security: $($entry.security_status)"
                if (Read-YesNo 'Đọc thêm đầy đủ YAML frontmatter qua Python/PyYAML?') {
                    [void](Invoke-EngineSafe @{ Info = $name })
                }
            } else {
                Write-Host "Không tìm thấy skill '$name' trong manifest." -ForegroundColor Yellow
            }
        }
        '4' {
            $mCount = Get-ManifestData; Write-Host "`n--- DANH SÁCH $($mCount.presets.Count) CANONICAL PRESETS, $(@($mCount.presets | ForEach-Object { $_.aliases }).Count) ALIASES & $(@($mCount.legacy_v4_1_presets.PSObject.Properties).Count) LEGACY V4.1 ---" -ForegroundColor Green
            [void](Invoke-EngineSafe @{ ListPresets = $true })
        }
        '5' {
            $m = Get-ManifestData
            $tgt = Read-TargetProject
            if (-not $tgt) { break }
            $agent = Read-AgentChoice
            $skills = Show-SkillSelection $m.skills
            if (-not $skills.Count) { Write-Host 'Đã hủy: chưa chọn skill.' -ForegroundColor Yellow; break }
            Write-Host "`n--- XEM TRƯỚC THAY ĐỔI (-Preview, 0 byte bị ghi) ---" -ForegroundColor Yellow
            $prevOk = Invoke-EngineSafe @{ Target = $tgt; Agent = $agent; Skill = $skills; Preview = $true }
            if (-not $prevOk) {
                Write-Host 'Xem trước thất bại — đã hủy thao tác ghi. Không có file nào bị thay đổi.' -ForegroundColor Red
                break
            }
            if (Read-YesNo 'Xác nhận ghi các thay đổi trên vào project đích?') {
                [void](Invoke-EngineSafe @{ Target = $tgt; Agent = $agent; Skill = $skills })
            } else {
                Write-Host 'Đã hủy cài đặt. Không có file nào bị thay đổi.'
            }
        }
        '6' {
            $m = Get-ManifestData
            $tgt = Read-TargetProject
            if (-not $tgt) { break }
            $agent = Read-AgentChoice
            $preset = Show-PresetSelection $m.presets
            if (-not $preset) { Write-Host 'Đã hủy: chưa chọn preset.' -ForegroundColor Yellow; break }
            $incSup = Read-YesNo 'Nạp thêm tầng supporting (-IncludeSupporting)?'
            $incOpt = Read-YesNo 'Nạp thêm tầng optional (-IncludeOptional)?'
            $leg = Read-YesNo 'Dùng danh sách tương thích ngược V4.1 (-LegacyCompat)?'
            $pArgs = @{ Target = $tgt; Agent = $agent; Preset = $preset }
            if ($incSup) { $pArgs['IncludeSupporting'] = $true }
            if ($incOpt) { $pArgs['IncludeOptional'] = $true }
            if ($leg) { $pArgs['LegacyCompat'] = $true }
            $previewArgs = $pArgs.Clone()
            $previewArgs['Preview'] = $true
            Write-Host "`n--- XEM TRƯỚC THAY ĐỔI (-Preview, 0 byte bị ghi) ---" -ForegroundColor Yellow
            $prevOk = Invoke-EngineSafe $previewArgs
            if (-not $prevOk) {
                Write-Host 'Xem trước thất bại — đã hủy thao tác ghi. Không có file nào bị thay đổi.' -ForegroundColor Red
                break
            }
            if (Read-YesNo 'Xác nhận ghi các thay đổi trên vào project đích?') {
                [void](Invoke-EngineSafe $pArgs)
            } else {
                Write-Host 'Đã hủy cài đặt. Không có file nào bị thay đổi.'
            }
        }
        '7' {
            $m = Get-ManifestData
            $tgt = Read-TargetProject
            if (-not $tgt) { break }
            $agent = Read-AgentChoice
            $mode = (Read-MenuInput 'Xem trước theo (1) Preset hoặc (2) Skill lẻ [1/2]: ').Trim()
            if ($mode -eq '2') {
                $skills = Show-SkillSelection $m.skills
                if ($skills.Count) {
                    [void](Invoke-EngineSafe @{ Target = $tgt; Agent = $agent; Skill = $skills; Preview = $true })
                }
            } else {
                $preset = Show-PresetSelection $m.presets
                if ($preset) {
                    $incSup = Read-YesNo 'Kèm -IncludeSupporting?'
                    $previewArgs = @{ Target = $tgt; Agent = $agent; Preset = $preset; Preview = $true }
                    if ($incSup) { $previewArgs['IncludeSupporting'] = $true }
                    [void](Invoke-EngineSafe $previewArgs)
                }
            }
        }
        '8' {
            $tgt = Read-TargetProject
            if (-not $tgt) { break }
            Write-Host "`n--- KIỂM TRA SKILL ĐÃ CÀI ---" -ForegroundColor Green
            $ledgerPath = Join-Path $tgt '.agents\installed-skills.json'
            if ([IO.File]::Exists($ledgerPath)) {
                $led = [IO.File]::ReadAllText($ledgerPath, $utf8) | ConvertFrom-Json
                Write-Host "Preset gần nhất: $($led.preset_applied) | Agent: $($led.agent_target) | Số skill quản lý: $($led.managed_skills.Count)"
                foreach ($row in $led.managed_skills) {
                    Write-Host "  - $($row.skill_name) (v$($row.version), tier=$($row.tier))"
                }
            }
            [void](Invoke-EngineSafe @{ Target = $tgt; Verify = $true })
        }
        '9' {
            $tgt = Read-TargetProject
            if (-not $tgt) { break }
            $ledgerPath = Join-Path $tgt '.agents\installed-skills.json'
            if (-not [IO.File]::Exists($ledgerPath)) {
                Write-Host "Không tìm thấy ledger $ledgerPath (không có skill do thư viện quản lý)." -ForegroundColor Yellow
                break
            }
            $led = [IO.File]::ReadAllText($ledgerPath, $utf8) | ConvertFrom-Json
            Write-Host 'Skill đang được quản lý trong project:'
            foreach ($row in $led.managed_skills) {
                Write-Host "  - $($row.skill_name) (tier=$($row.tier))"
            }
            $raw = (Read-MenuInput 'Nhập tên skill cần gỡ (phân cách dấu phẩy): ').Trim()
            if (-not $raw) { break }
            $remList = @($raw -split ',' | ForEach-Object { $_.Trim() } | Where-Object { $_ })
            Write-Host "`n--- XEM TRƯỚC GỠ BỎ (-Preview) ---" -ForegroundColor Yellow
            $prevOk = Invoke-EngineSafe @{ Target = $tgt; Remove = $remList; Preview = $true }
            if (-not $prevOk) {
                Write-Host 'Xem trước thất bại — đã hủy thao tác gỡ bỏ.' -ForegroundColor Red
                break
            }
            if (Read-YesNo 'Xác nhận backup và gỡ các skill trên?') {
                [void](Invoke-EngineSafe @{ Target = $tgt; Remove = $remList })
            } else {
                Write-Host 'Đã hủy gỡ bỏ.'
            }
        }
        '10' {
            $tgt = Read-TargetProject
            if (-not $tgt) { break }
            Write-Host '  1. Tạo Backup (-Backup)'
            Write-Host '  2. Khôi phục từ Backup (-Restore)'
            Write-Host '  3. Rollback giao dịch đã commit (-Rollback <txId>)'
            Write-Host '  4. Khôi phục giao dịch bị ngắt (-Recover)'
            $sub = (Read-MenuInput 'Chọn thao tác [1-4]: ').Trim()
            switch ($sub) {
                '1' {
                    $prevOk = Invoke-EngineSafe @{ Target = $tgt; Backup = $true; Preview = $true }
                    if (-not $prevOk) {
                        Write-Host 'Xem trước backup thất bại — đã hủy thao tác.' -ForegroundColor Red
                        break
                    }
                    if (Read-YesNo 'Xác nhận tạo bản sao lưu (-Backup)?') {
                        [void](Invoke-EngineSafe @{ Target = $tgt; Backup = $true })
                    } else {
                        Write-Host 'Đã hủy backup.'
                    }
                }
                '2' {
                    $bakRoot = Join-Path $tgt '.agents-tx\backups'
                    if ([IO.Directory]::Exists($bakRoot)) {
                        Write-Host 'Các snapshot hiện có:'
                        Get-ChildItem -LiteralPath $bakRoot -Directory | Sort-Object Name -Descending | ForEach-Object { Write-Host "  $($_.FullName)" }
                    }
                    $snap = (Read-MenuInput 'Nhập đường dẫn đầy đủ snapshot backup: ').Trim().Trim('"')
                    if ($snap) {
                        $prevOk = Invoke-EngineSafe @{ Target = $tgt; Restore = $snap; Preview = $true }
                        if (-not $prevOk) {
                            Write-Host 'Xem trước khôi phục thất bại — đã hủy thao tác.' -ForegroundColor Red
                            break
                        }
                        if (Read-YesNo 'Xác nhận khôi phục từ snapshot này?') {
                            [void](Invoke-EngineSafe @{ Target = $tgt; Restore = $snap })
                        }
                    }
                }
                '3' {
                    $txRoot = Join-Path $tgt '.agents-tx'
                    if ([IO.Directory]::Exists($txRoot)) {
                        Write-Host 'Các giao dịch gần đây:'
                        Get-ChildItem -LiteralPath $txRoot -Directory | Where-Object { $_.Name -match '^[0-9]{8}T' } | Sort-Object Name -Descending | ForEach-Object { Write-Host "  $($_.Name)" }
                    }
                    $tx = (Read-MenuInput 'Nhập txId cần rollback: ').Trim()
                    if ($tx) {
                        $prevOk = Invoke-EngineSafe @{ Target = $tgt; Rollback = $tx; Preview = $true }
                        if (-not $prevOk) {
                            Write-Host 'Xem trước rollback thất bại — đã hủy thao tác.' -ForegroundColor Red
                            break
                        }
                        if (Read-YesNo "Xác nhận rollback giao dịch $tx?") {
                            [void](Invoke-EngineSafe @{ Target = $tgt; Rollback = $tx })
                        }
                    }
                }
                '4' {
                    $prevOk = Invoke-EngineSafe @{ Target = $tgt; Recover = $true; Preview = $true }
                    if (-not $prevOk) {
                        Write-Host 'Xem trước -Recover thất bại — đã hủy thao tác.' -ForegroundColor Red
                        break
                    }
                    if (Read-YesNo 'Xác nhận chạy -Recover?') {
                        [void](Invoke-EngineSafe @{ Target = $tgt; Recover = $true })
                    }
                }
                default { Write-Host 'Lựa chọn không hợp lệ.' -ForegroundColor Yellow }
            }
        }
        '11' {
            Write-Host "`n--- KIỂM TRA TÍNH TOÀN VẸN THƯ VIỆN (SHA-256) ---" -ForegroundColor Green
            $m = Get-ManifestData
            $ok = 0
            $bad = @()
            foreach ($s in $m.skills) {
                $sd = Join-Path $SkillsRoot $s.skill_name
                if (-not [IO.Directory]::Exists($sd)) {
                    $bad += "$($s.skill_name) (THIẾU THƯ MỤC)"
                    continue
                }
                $actual = Get-TreeSha256 $sd
                if ($actual -eq $s.checksum -and $actual -eq $s.verification_evidence.skill_tree_sha256) {
                    $ok++
                } else {
                    $bad += "$($s.skill_name) (SAI SHA-256)"
                }
            }
            Write-Host "Kết quả: $ok / $($m.skills.Count) skill khớp SHA-256 manifest."
            Write-Host "Presets: $($m.presets.Count) canonical | Aliases: $(@($m.presets | ForEach-Object { $_.aliases }).Count) | Legacy V4.1: $(@($m.legacy_v4_1_presets.PSObject.Properties).Count)"
            if ($bad.Count -gt 0) {
                Write-Host "Phát hiện lỗi: $($bad -join '; ')" -ForegroundColor Red
            } else {
                Write-Host 'Trạng thái: TOÀN VẸN (0 sai lệch).' -ForegroundColor Green
            }
        }
        '12' {
            Write-Host "`n--- HƯỚNG DẪN NHANH ---" -ForegroundColor Cyan
            Write-Host '1. Xem QUICKSTART.md (hướng dẫn 5 phút + 13 ví dụ thực tế).'
            Write-Host '2. Xem README.md (tổng quan, kiến trúc, benchmark, giới hạn).'
            Write-Host '3. Cả Codex CLI và Antigravity dùng chung <Project>\.agents\skills\.'
            Write-Host '4. Lệnh mẫu: .\use-skills.ps1 -Preset continual-learning -Target "D:\DuAn" -Preview'
            Write-Host '5. Mặc định chỉ nạp primary + token-budget-guard; không cài global; không tự sửa project thật.'
            Write-Host '6. Lưu ý: Mức kiểm chứng hiện tại là V5.1.1-Hardened (xem docs/INDEPENDENT_REVIEWS.md).'
        }
        '13' {
            $tgt = Read-TargetProject
            if (-not $tgt) { break }
            Write-Host "`n--- XEM TRƯỚC NÂNG CẤP (-Upgrade -Preview, 0 byte bị ghi) ---" -ForegroundColor Yellow
            $prevOk = Invoke-EngineSafe @{ Target = $tgt; Upgrade = $true; Preview = $true }
            if (-not $prevOk) {
                Write-Host 'Xem trước nâng cấp thất bại — đã hủy thao tác ghi.' -ForegroundColor Red
                break
            }
            if (Read-YesNo 'Xác nhận sao lưu và nâng cấp các skill/policy đã lỗi thời (OUTDATED)?') {
                [void](Invoke-EngineSafe @{ Target = $tgt; Upgrade = $true })
            } else {
                Write-Host 'Đã hủy nâng cấp. Không có file nào bị thay đổi.'
            }
        }
        default {
            Write-Host 'Vui lòng chọn số từ 0 đến 13.' -ForegroundColor Yellow
        }
    }
}
