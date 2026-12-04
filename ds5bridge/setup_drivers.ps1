<#
    DS5 Bridge - 驱动安装助手
    安装 / 升级 Nefarius ViGEmBus（虚拟 XInput 手柄内核驱动）与 HidHide（隐藏物理手柄，避免双重输入）

    用法：右键“以管理员身份运行”本脚本，或在管理员 PowerShell 中执行：
        powershell -ExecutionPolicy Bypass -File setup_drivers.ps1
#>

$ErrorActionPreference = "Stop"

# ---- 提权 ----------------------------------------------------------------
$isAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()
           ).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
if (-not $isAdmin) {
    Write-Host "需要管理员权限，正在重新以管理员身份启动 ..." -ForegroundColor Yellow
    Start-Process powershell -Verb RunAs -ArgumentList '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', "`"$PSCommandPath`""
    exit 0
}

$tmp = Join-Path $env:TEMP "ds5bridge_drivers"
New-Item -ItemType Directory -Force -Path $tmp | Out-Null

$VIGEM_URL = "https://github.com/nefarius/ViGEmBus/releases/download/v1.22.0/ViGEmBus_1.22.0_x64_x86_arm64.exe"
$HIDHIDE_URL = "https://github.com/nefarius/HidHide/releases/download/v1.5.230.0/HidHide_1.5.230_x64.exe"

function Get-ServiceVersion($name) {
    $key = "HKLM:\SYSTEM\CurrentControlSet\Services\$name"
    if (Test-Path $key) {
        try {
            $p = Join-Path $key "Parameters"
            if (Test-Path $p) { return (Get-ItemProperty $p).DriverVersion }
        } catch { }
        $img = (Get-ItemProperty $key).ImagePath
        if ($img) {
            $file = $img -replace '^\\SystemRoot', $env:SystemRoot -replace '^system32', 'System32'
            if (Test-Path $file) {
                return (Get-Item $file).VersionInfo.FileVersion
            }
        }
    }
    return $null
}

function Install-Component($name, $url, $fileName, $switch) {
    $path = Join-Path $tmp $fileName
    Write-Host "`n=== $name ===" -ForegroundColor Cyan
    Write-Host "下载: $url"
    try {
        Invoke-WebRequest -Uri $url -OutFile $path -UseBasicParsing
    } catch {
        Write-Host "下载失败: $($_.Exception.Message)" -ForegroundColor Red
        Write-Host "请手动下载后运行安装包。" -ForegroundColor Yellow
        return $false
    }
    Write-Host "安装中（请在弹出的窗口中完成安装）..."
    try {
        $p = Start-Process -FilePath $path -ArgumentList $switch -Wait -PassThru
        Write-Host "安装程序退出码: $($p.ExitCode)"
    } catch {
        Write-Host "静默安装失败，改为交互安装 ..." -ForegroundColor Yellow
        Start-Process -FilePath $path -Wait
    }
    return $true
}

Write-Host "=============================================" -ForegroundColor Cyan
Write-Host " DS5 Bridge 驱动安装助手" -ForegroundColor Cyan
Write-Host "=============================================" -ForegroundColor Cyan

$oldV = Get-ServiceVersion "ViGEmBus"
$oldH = Get-ServiceVersion "HidHide"
Write-Host "当前 ViGEmBus 版本 : $(if($oldV){$oldV}else{'未安装'})"
Write-Host "当前 HidHide  版本 : $(if($oldH){$oldH}else{'未安装'})"

Write-Host "`n说明：" -ForegroundColor Yellow
Write-Host "  * ViGEmBus 提供虚拟 Xbox 360 手柄，让只支持 XInput 的游戏和串流主机能看到手柄。"
Write-Host "  * 1.17.x 已停止维护，本脚本会安装最后的正式版 1.22.0（微软签名，无需测试模式）。"
Write-Host "  * HidHide 用于把物理 DualSense 从游戏里隐藏，避免游戏同时读到真实手柄和虚拟手柄（双重输入）。"

$ans = Read-Host "`n继续安装? [Y/n]"
if ($ans -ne "" -and $ans -notmatch "^[Yy]") { Write-Host "已取消。"; exit 0 }

Install-Component -name "ViGEmBus 1.22.0 (虚拟 XInput 手柄)" -url $VIGEM_URL `
    -fileName "ViGEmBus_1.22.0.exe" -switch "/exenoui /qn" | Out-Null

Install-Component -name "HidHide 1.5.230.0 (隐藏物理手柄)" -url $HIDHIDE_URL `
    -fileName "HidHide_1.5.230_x64.exe" -switch "/exenoui /qn" | Out-Null

Write-Host "`n=== 安装结果 ===" -ForegroundColor Cyan
$newV = Get-ServiceVersion "ViGEmBus"
$newH = Get-ServiceVersion "HidHide"
Write-Host "ViGEmBus : $(if($newV){$newV}else{'未检测到'})"
Write-Host "HidHide  : $(if($newH){$newH}else{'未检测到'})"

Write-Host "`n重要：内核驱动需要重启系统后才会生效。" -ForegroundColor Yellow
Write-Host "重启后运行： python ds5bridge/cli.py list" -ForegroundColor Green

$reboot = Read-Host "`n现在重启电脑? [y/N]"
if ($reboot -match "^[Yy]") {
    Restart-Computer -Force
}
