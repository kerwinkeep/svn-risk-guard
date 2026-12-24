param(
    [switch]$Preflight,
    [switch]$Auto
)

$ErrorActionPreference = "Stop"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$BaseDir = Split-Path -Parent $MyInvocation.MyCommand.Path

function Refresh-SessionPath {
    $machine = [Environment]::GetEnvironmentVariable("Path", "Machine")
    $user = [Environment]::GetEnvironmentVariable("Path", "User")
    $combined = @($user, $machine) -join ";"
    if ($combined.Trim(";")) {
        $env:Path = $combined
    }
    foreach ($extra in @(
        "C:\Program Files\TortoiseSVN\bin",
        "C:\Program Files (x86)\TortoiseSVN\bin"
    )) {
        if ((Test-Path $extra) -and ($env:Path -notlike "*$extra*")) {
            $env:Path = "$extra;$env:Path"
        }
    }
}

function Get-PythonInfo {
    Refresh-SessionPath
    $cmd = Get-Command python.exe -ErrorAction SilentlyContinue
    if (-not $cmd) {
        $pyDir = Join-Path $env:LOCALAPPDATA "Programs\Python"
        if (Test-Path $pyDir) {
            $cand = Get-ChildItem $pyDir -Directory -Filter "Python3*" | Sort-Object Name -Descending | ForEach-Object {
                Join-Path $_.FullName "python.exe"
            } | Where-Object { Test-Path $_ } | Select-Object -First 1
            if ($cand) {
                $dir = Split-Path -Parent $cand
                $env:Path = "$dir;$(Join-Path $dir 'Scripts');$env:Path"
                $cmd = Get-Command $cand -ErrorAction SilentlyContinue
            }
        }
    }
    if (-not $cmd) { return $null }
    try {
        $verStr = & $cmd.Source -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}')" 2>$null
        if (-not $verStr) { return $null }
        $v = [version]$verStr.Trim()
        return @{ Exe = $cmd.Source; Version = $v; Ok = ($v -ge [version]"3.11.0") }
    } catch {
        return $null
    }
}

function Test-PyWin32($pythonExe) {
    if (-not $pythonExe) { return $false }
    & $pythonExe -c "import win32com.client; from win32com.propsys import propsys, pscon" 2>$null | Out-Null
    return ($LASTEXITCODE -eq 0)
}

function Test-SvnCli {
    Refresh-SessionPath
    $svn = Get-Command svn.exe -ErrorAction SilentlyContinue
    if ($svn) { return $svn.Source }
    return $null
}

function Test-WebView2Runtime {
    $guid = "{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}"
    $keys = @(
        "HKLM:\SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\$guid",
        "HKLM:\SOFTWARE\Microsoft\EdgeUpdate\Clients\$guid",
        "HKCU:\SOFTWARE\Microsoft\EdgeUpdate\Clients\$guid"
    )
    foreach ($k in $keys) {
        if (Test-Path $k) {
            $pv = (Get-ItemProperty -Path $k -Name pv -ErrorAction SilentlyContinue).pv
            if ($pv -and $pv -ne "0.0.0.0") { return $pv }
        }
    }
    $wvFolder = "C:\Program Files (x86)\Microsoft\EdgeWebView\Application"
    if (Test-Path $wvFolder) {
        $verDir = Get-ChildItem $wvFolder -Directory -ErrorAction SilentlyContinue | Where-Object { $_.Name -match '^\d+\.' } | Select-Object -First 1
        if ($verDir) { return $verDir.Name }
    }
    return $null
}

function Has-Winget {
    return [bool](Get-Command winget.exe -ErrorAction SilentlyContinue)
}

function Install-Python313 {
    Write-Host "  -> 正在安装 Python 3.13..." -ForegroundColor Cyan
    if (Has-Winget) {
        & winget install --id Python.Python.3.13 -e --source winget --accept-package-agreements --accept-source-agreements --override "/quiet InstallAllUsers=0 PrependPath=1 Include_test=0"
        Refresh-SessionPath
        $info = Get-PythonInfo
        if ($info -and $info.Ok) { return $true }
    }
    try {
        $installer = Join-Path $env:TEMP "python-3.13.2-amd64.exe"
        Write-Host "  -> 正在从官网下载 Python 3.13 安装程序..." -ForegroundColor Cyan
        Invoke-WebRequest -Uri "https://www.python.org/ftp/python/3.13.2/python-3.13.2-amd64.exe" -OutFile $installer -UseBasicParsing
        Start-Process -FilePath $installer -ArgumentList "/quiet", "InstallAllUsers=0", "PrependPath=1", "Include_test=0" -Wait
        Remove-Item $installer -Force -ErrorAction SilentlyContinue
        Refresh-SessionPath
        $info = Get-PythonInfo
        return ($info -and $info.Ok)
    } catch {
        Write-Host "  [失败] Python 自动安装出错: $_" -ForegroundColor Red
        return $false
    }
}

function Install-PyWin32($pythonExe) {
    Write-Host "  -> 正在安装 pywin32..." -ForegroundColor Cyan
    $req = Join-Path $BaseDir "requirements.txt"
    & $pythonExe -m pip install -r $req --disable-pip-version-check
    if ($LASTEXITCODE -ne 0) {
        Write-Host "  -> 默认源较慢或不可达，切换国内镜像重试..." -ForegroundColor Yellow
        & $pythonExe -m pip install -r $req -i https://pypi.tuna.tsinghua.edu.cn/simple --disable-pip-version-check
    }
    return (Test-PyWin32 $pythonExe)
}

function Install-TortoiseSvnCli {
    Write-Host "  -> 正在安装 / 补全 TortoiseSVN（含命令行组件 svn.exe）..." -ForegroundColor Cyan
    if (Has-Winget) {
        & winget install --id TortoiseSVN.TortoiseSVN -e --source winget --accept-package-agreements --accept-source-agreements --override "/qn ADDLOCAL=ALL"
        Refresh-SessionPath
        if (Test-SvnCli) { return $true }
    }
    Write-Host "  [提示] 自动安装未能补全 svn.exe，请手动安装 TortoiseSVN 并勾选 command line client tools：" -ForegroundColor Yellow
    Write-Host "         https://tortoisesvn.net/downloads.html" -ForegroundColor Yellow
    return $false
}

function Install-WebView2 {
    Write-Host "  -> 正在安装 Microsoft Edge WebView2 Runtime..." -ForegroundColor Cyan
    if (Has-Winget) {
        & winget install --id Microsoft.EdgeWebView2Runtime -e --source winget --accept-package-agreements --accept-source-agreements
        if (Test-WebView2Runtime) { return $true }
    }
    try {
        $boot = Join-Path $env:TEMP "MicrosoftEdgeWebview2Setup.exe"
        Invoke-WebRequest -Uri "https://go.microsoft.com/fwlink/p/?LinkId=2124703" -OutFile $boot -UseBasicParsing
        Start-Process -FilePath $boot -ArgumentList "/silent", "/install" -Wait
        Remove-Item $boot -Force -ErrorAction SilentlyContinue
        return [bool](Test-WebView2Runtime)
    } catch {
        Write-Host "  [失败] WebView2 自动安装出错: $_" -ForegroundColor Red
        return $false
    }
}

Write-Host ""
Write-Host "=== SVN Risk Guard 环境检查与自动配置 ===" -ForegroundColor Green
Write-Host ""

$pyInfo = Get-PythonInfo
$hasPyWin32 = if ($pyInfo -and $pyInfo.Ok) { Test-PyWin32 $pyInfo.Exe } else { $false }
$svnExe = Test-SvnCli
$wv2Ver = Test-WebView2Runtime

Write-Host ("[1/4] Python 3.11+     : " + $(if ($pyInfo -and $pyInfo.Ok) { "已就绪 ($($pyInfo.Version))" } elseif ($pyInfo) { "版本过低 ($($pyInfo.Version))，需升级" } else { "未安装" }))
Write-Host ("[2/4] pywin32 依赖     : " + $(if ($hasPyWin32) { "已就绪" } else { "未安装" }))
Write-Host ("[3/4] SVN 命令行工具   : " + $(if ($svnExe) { "已就绪 ($svnExe)" } else { "未检测到 svn.exe" }))
Write-Host ("[4/4] WebView2 Runtime : " + $(if ($wv2Ver) { "已就绪 ($wv2Ver)" } else { "未安装" }))
Write-Host ""

$needSystemInstall = @()
if (-not ($pyInfo -and $pyInfo.Ok)) { $needSystemInstall += "Python 3.13" }
if (-not $svnExe) { $needSystemInstall += "TortoiseSVN (含 command line client tools)" }
if (-not $wv2Ver) { $needSystemInstall += "Microsoft Edge WebView2 Runtime" }

if ($Preflight) {
    if ($needSystemInstall.Count -eq 0 -and $hasPyWin32) {
        exit 0
    }
    exit 1
}

if ($needSystemInstall.Count -gt 0) {
    Write-Host ("检测到缺少以下系统前置环境：" + ($needSystemInstall -join "、")) -ForegroundColor Yellow
    $proceed = $true
    if (-not $Auto) {
        $ans = Read-Host "是否现在自动安装/升级上述环境？[Y/n]（直接回车确认）"
        if ($ans -match '^[nN]') { $proceed = $false }
    }
    if (-not $proceed) {
        Write-Host "已取消自动安装。请参考 安装须知.md 手动安装后重试。" -ForegroundColor Yellow
        exit 1
    }

    if (-not ($pyInfo -and $pyInfo.Ok)) {
        if (-not (Install-Python313)) {
            Write-Host "[错误] Python 3.11+ 未就绪，请手动安装后重试：https://www.python.org/downloads/windows/" -ForegroundColor Red
            exit 1
        }
        $pyInfo = Get-PythonInfo
    }

    if (-not $svnExe) {
        if (-not (Install-TortoiseSvnCli)) {
            exit 1
        }
        $svnExe = Test-SvnCli
    }

    if (-not $wv2Ver) {
        if (-not (Install-WebView2)) {
            Write-Host "[警告] WebView2 未能自动安装，将回退兼容界面运行。" -ForegroundColor Yellow
        }
    }
}

if (-not (Test-PyWin32 $pyInfo.Exe)) {
    if (-not (Install-PyWin32 $pyInfo.Exe)) {
        Write-Host "[错误] pywin32 安装失败，请检查网络后重试。" -ForegroundColor Red
        exit 1
    }
}

Write-Host "所有前置环境已就绪，正在启动安装向导..." -ForegroundColor Green

$exePath = Join-Path $BaseDir "SVN Risk Guard.exe"
$wvLoader = Join-Path $BaseDir "webview2\WebView2Loader.dll"
if ((Test-Path $exePath) -and (Test-Path $wvLoader) -and (Test-WebView2Runtime)) {
    Start-Process -FilePath $exePath -ArgumentList "--wizard" -WorkingDirectory $BaseDir
    exit 0
}

$pyw = Join-Path (Split-Path -Parent $pyInfo.Exe) "pythonw.exe"
$runner = if (Test-Path $pyw) { $pyw } else { $pyInfo.Exe }
Start-Process -FilePath $runner -ArgumentList "-B", "-X", "utf8", "`"$(Join-Path $BaseDir 'installer_wizard.py')`"" -WorkingDirectory $BaseDir
exit 0
