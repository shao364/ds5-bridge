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
& $py -c "import struct;print('bits',struct.calcsize('P')*8)"

if (Test-Path "F:\") {
    $env:PIP_CACHE_DIR = "F:\cache\pip"
    Write-Output ("pip_cache=" + $env:PIP_CACHE_DIR)
} else {
    Write-Output "pip_cache=default (F: not found)"
}

Write-Output "=== PYINSTALLER ==="
& $py -m PyInstaller --version
if ($LASTEXITCODE -ne 0) {
    Write-Output "installing pyinstaller..."
    & $py -m pip install --disable-pip-version-check --no-input pyinstaller
    Write-Output ("pip_exit=" + $LASTEXITCODE)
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
    Copy-Item $built (Join-Path $outp ($exeName + ".exe")) -Force
    Write-Output ("copied=" + (Join-Path $outp ($exeName + ".exe")))

    Write-Output "=== SMOKE ==="
    $target = Join-Path $outp ($exeName + ".exe")
    Start-Process -FilePath $target | Out-Null
    Start-Sleep -Seconds 6
    $alive = @(Get-Process -Name $exeName -ErrorAction SilentlyContinue).Count
    Write-Output ("SMOKE_ALIVE_PROCS=" + $alive)
    Get-Process -Name $exeName -ErrorAction SilentlyContinue | Stop-Process -Force
} else {
    Write-Output "BUILD_FAILED: exe not found"
}
Write-Output "=== END ==="
