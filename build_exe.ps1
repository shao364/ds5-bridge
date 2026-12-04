$ErrorActionPreference = "Continue"
$py = "C:\Users\cheng\AppData\Local\Programs\Python\Python310\python.exe"
$ws = (Get-Location).Path
$src = Join-Path $ws "ds5bridge"
$entry = Join-Path $src "app.py"
$work = Join-Path $ws "build_exe"
$dist = Join-Path $work "dist"
$outp = Join-Path $ws "outputs"
$exeName = "DS5Bridge"

Write-Output "=== ENV ==="
Write-Output ("ws=" + $ws)
& $py --version

# Read version from ds5bridge/version.py (regex, no python call). Fallback 0.0.0.
$ver = "0.0.0"
$vm = Select-String -Path (Join-Path $src "version.py") -Pattern '__version__\s*=\s*"([0-9A-Za-z.\-]+)"'
if ($vm) { $ver = $vm.Matches[0].Groups[1].Value }
Write-Output ("version=" + $ver)

if (Test-Path "F:\") {
    $env:PIP_CACHE_DIR = "F:\cache\pip"
    Write-Output ("pip_cache=" + $env:PIP_CACHE_DIR)
} else {
    Write-Output "pip_cache=default (F: not found)"
}

Write-Output "=== PYINSTALLER ==="
& $py -m PyInstaller --version
if ($LASTEXITCODE -ne 0) {
    & $py -m pip install --disable-pip-version-check --no-input pyinstaller
    & $py -m PyInstaller --version
}

Write-Output "=== BUILD ==="
New-Item -ItemType Directory -Force -Path $work | Out-Null
$pyiArgs = @(
    "-m", "PyInstaller",
    "--noconfirm", "--clean", "--onefile", "--windowed", "--noupx",
    "--log-level", "WARN",
    "--name", $exeName,
    "--paths", $src,
    "--hidden-import", "engine",
    "--hidden-import", "protocol",
    "--hidden-import", "hid_backend",
    "--hidden-import", "triggers",
    "--hidden-import", "input_map",
    "--hidden-import", "vigem",
    "--hidden-import", "hidhide",
    "--hidden-import", "version",
    "--add-data", ((Join-Path $src "dualsense_small.png") + ";."),
    "--add-data", ((Join-Path $src "dualsense.png") + ";."),
    "--distpath", $dist,
    "--workpath", (Join-Path $work "build"),
    "--specpath", $work,
    $entry
)
& $py @pyiArgs
Write-Output ("pyi_exit=" + $LASTEXITCODE)

$built = Join-Path $dist ($exeName + ".exe")
if (Test-Path $built) {
    $sz = [math]::Round((Get-Item $built).Length / 1MB, 1)
    Write-Output ("BUILT_OK size_mb=" + $sz)
    New-Item -ItemType Directory -Force -Path $outp | Out-Null
    # Versioned artifact name (never overwrite previous releases)
    $verExe = Join-Path $outp ($exeName + "-v" + $ver + ".exe")
    Copy-Item $built $verExe -Force
    Write-Output ("versioned_exe=" + $verExe)
    # Convenience latest copy
    Copy-Item $built (Join-Path $outp ($exeName + ".exe")) -Force

    Write-Output "=== SMOKE ==="
    Start-Process -FilePath $verExe | Out-Null
    Start-Sleep -Seconds 6
    $alive = @(Get-Process -ErrorAction SilentlyContinue | Where-Object { $_.ProcessName -like "$exeName*" }).Count
    Write-Output ("SMOKE_ALIVE_PROCS=" + $alive)
    Get-Process -ErrorAction SilentlyContinue | Where-Object { $_.ProcessName -like "$exeName*" } | Stop-Process -Force
} else {
    Write-Output "BUILD_FAILED: exe not found"
}
Write-Output "=== END ==="
