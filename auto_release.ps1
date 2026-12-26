# Personal fork four-segment release script (vMAJOR.MINOR.PATCH.REV)
param(
    [switch]$DryRun
)
[Console]::InputEncoding  = [System.Text.Encoding]::UTF8
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$OutputEncoding = [Console]::OutputEncoding

git config i18n.commitEncoding utf-8 | Out-Null
git config i18n.logOutputEncoding utf-8 | Out-Null

$UPSTREAM_URL = "https://github.com/AliceJump/ok-gf2.git"

function Get-NextForkVersion {
    $output = python scripts/release/auto_release.py --next-only 2>&1
    if ($LASTEXITCODE -eq 0) {
        $candidate = ($output | Select-Object -Last 1).Trim()
        if ($candidate -match '^v\d+\.\d+\.\d+\.\d+$') {
            return $candidate
        }
    }

    # Fallback pure PowerShell calculation if Python is unavailable
    $bases = New-Object System.Collections.Generic.List[string]
    $revsByBase = @{}

    $localTags = git tag -l 2>&1
    foreach ($tag in $localTags) {
        $t = "$tag".Trim()
        if ($t -match '^v(\d+)\.(\d+)\.(\d+)(?:\.(\d+))?$') {
            $base = "{0:D6}.{1:D6}.{2:D6}" -f [int]$matches[1], [int]$matches[2], [int]$matches[3]
            if (-not $bases.Contains($base)) { $bases.Add($base) }
            if ($matches[4]) {
                if (-not $revsByBase.ContainsKey($base)) { $revsByBase[$base] = New-Object System.Collections.Generic.List[int] }
                $revsByBase[$base].Add([int]$matches[4])
            }
        }
    }

    $upstreamLines = git ls-remote --tags --refs $UPSTREAM_URL 2>&1
    if ($LASTEXITCODE -eq 0) {
        foreach ($line in $upstreamLines) {
            if ("$line" -match 'refs/tags/v(\d+)\.(\d+)\.(\d+)$') {
                $base = "{0:D6}.{1:D6}.{2:D6}" -f [int]$matches[1], [int]$matches[2], [int]$matches[3]
                if (-not $bases.Contains($base)) { $bases.Add($base) }
            }
        }
    }

    if ($bases.Count -eq 0) {
        return "v0.0.1.1"
    }

    $maxBase = ($bases | Sort-Object | Select-Object -Last 1)
    $parts = $maxBase -split '\.'
    $major = [int]$parts[0]
    $minor = [int]$parts[1]
    $patch = [int]$parts[2]

    $nextRev = 1
    if ($revsByBase.ContainsKey($maxBase) -and $revsByBase[$maxBase].Count -gt 0) {
        $maxRev = ($revsByBase[$maxBase] | Measure-Object -Maximum).Maximum
        $nextRev = [int]$maxRev + 1
    }

    return "v$major.$minor.$patch.$nextRev"
}

Write-Host ""
Write-Host ("=" * 60)
Write-Host "个人仓四段版本发布脚本 (vMAJOR.MINOR.PATCH.REV)" -ForegroundColor Cyan
Write-Host ("=" * 60)

$nextTag = Get-NextForkVersion
if ($nextTag -notmatch '^v\d+\.\d+\.\d+\.\d+$') {
    Write-Host "[错误] 计算出的版本号不是合法四段格式: $nextTag" -ForegroundColor Red
    exit 1
}

Write-Host "新版本: $nextTag" -ForegroundColor Cyan

if ($DryRun) {
    Write-Host "演习模式：" -ForegroundColor Yellow
    Write-Host "  创建标签: $nextTag"
    Write-Host "  推送命令: git push origin $nextTag"
    exit 0
}

$status = git status --porcelain 2>&1
if ($status) {
    Write-Host "[警告] 工作区有未提交更改：" -ForegroundColor Yellow
    Write-Host $status
    $response = Read-Host "是否继续？(y/N)"
    if ($response -ine "y") { exit 1 }
}

$confirm = Read-Host "确认创建并推送四段标签 $nextTag？(Y/n)"
if ($confirm -ieq "n") {
    Write-Host "操作已取消" -ForegroundColor Red
    exit 1
}

git rev-parse -q --verify "refs/tags/$nextTag" 2>&1 | Out-Null
if ($LASTEXITCODE -eq 0) {
    Write-Host "[错误] 标签已存在: $nextTag" -ForegroundColor Red
    exit 1
}

git push 2>&1 | Out-Null
if ($LASTEXITCODE -ne 0) {
    Write-Host "[错误] 推送 commit 失败" -ForegroundColor Red
    exit 1
}

$message = (git log -1 --pretty=%B 2>&1).Trim()
if (-not $message) { $message = $nextTag }

git tag -a $nextTag -m "$message" 2>&1 | Out-Null
if ($LASTEXITCODE -ne 0) {
    Write-Host "[错误] 创建标签失败" -ForegroundColor Red
    exit 1
}

git push origin $nextTag 2>&1 | Out-Null
if ($LASTEXITCODE -ne 0) {
    Write-Host "[错误] 推送标签失败，可手动执行: git push origin $nextTag" -ForegroundColor Red
    exit 1
}

Write-Host "[成功] 已发布四段版本: $nextTag" -ForegroundColor Green
