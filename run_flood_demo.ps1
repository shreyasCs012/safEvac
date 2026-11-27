param(
  [string]$OutputDir = "outputs/flood_demo",
  [double]$RainMmHr = 60,
  [double]$RainMinutes = 45,
  [double]$DurationMinutes = 60
)

$ErrorActionPreference = "Stop"
$repoRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$outputRoot = Join-Path $repoRoot $OutputDir
$runId = Get-Date -Format "yyyyMMdd_HHmmss_fff"
$runPath = Join-Path $outputRoot "run_$runId"
New-Item -ItemType Directory -Path $runPath -ErrorAction Stop | Out-Null

$backendPython = Join-Path $repoRoot "backend/.venv-flood/Scripts/python.exe"
if (-not (Test-Path $backendPython)) { $backendPython = (Get-Command python -ErrorAction Stop).Source }
Write-Host "Running flood scenario with $backendPython ..."
& $backendPython (Join-Path $repoRoot "backend/run_flood_demo.py") `
  --output-dir $runPath `
  --rain-mm-hr $RainMmHr `
  --rain-minutes $RainMinutes `
  --duration-minutes $DurationMinutes
if ($LASTEXITCODE -ne 0) { throw "Flood simulation failed (exit $LASTEXITCODE)." }

$metadataPath = Join-Path $runPath "run_metadata.json"
$requiredNames = @("terrain.tif", "maximum_depth.tif", "flood_extent.tif", "preliminary_relative_risk.tif", "flood_progression.gif", "run_metadata.json")
foreach ($name in $requiredNames) {
  $requiredPath = Join-Path $runPath $name
  if (-not (Test-Path -LiteralPath $requiredPath -PathType Leaf)) { throw "Expected simulation output is missing: $requiredPath" }
  if ((Get-Item -LiteralPath $requiredPath).Length -le 0) { throw "Simulation output is empty: $requiredPath" }
}
$metadata = Get-Content -LiteralPath $metadataPath -Raw | ConvertFrom-Json
if (-not $metadata.snapshot_files -or $metadata.snapshot_files.Count -lt 2) { throw "Run metadata does not list at least two time-step rasters." }
foreach ($snapshot in $metadata.snapshot_files) {
  if ([IO.Path]::GetFileName($snapshot) -ne $snapshot) { throw "Unsafe snapshot filename in run metadata: $snapshot" }
  $snapshotPath = Join-Path $runPath $snapshot
  if (-not (Test-Path -LiteralPath $snapshotPath -PathType Leaf) -or (Get-Item -LiteralPath $snapshotPath).Length -le 0) {
    throw "Expected time-step raster is missing or empty: $snapshotPath"
  }
}
Write-Host "Verified $($metadata.snapshot_files.Count) time-step rasters and all required simulation outputs."

$qgisInstallCandidates = @(
  (Get-ChildItem -LiteralPath "C:\Program Files" -Directory -Filter "QGIS*" -ErrorAction SilentlyContinue |
    Sort-Object Name -Descending | ForEach-Object { $_.FullName })
  (Get-ChildItem -LiteralPath "C:\Program Files (x86)" -Directory -Filter "QGIS*" -ErrorAction SilentlyContinue |
    Sort-Object Name -Descending | ForEach-Object { $_.FullName })
) | Select-Object -Unique
$qgisInstall = $qgisInstallCandidates | Where-Object {
  (Test-Path -LiteralPath (Join-Path $_ "bin/qgis-bin.exe")) -and
  (Test-Path -LiteralPath (Join-Path $_ "bin/qgis.bat")) -and
  (Test-Path -LiteralPath (Join-Path $_ "bin/python-qgis.bat"))
} | Select-Object -First 1
if (-not $qgisInstall) {
  throw "Could not find a QGIS install containing qgis-bin.exe, qgis.bat and python-qgis.bat. Simulation outputs remain in $runPath."
}
$qgisExe = Join-Path $qgisInstall "bin/qgis-bin.exe"
$qgisPython = Join-Path $qgisInstall "bin/python-qgis.bat"

# Keep each run's rasters and QGIS project immutable so a running QGIS session
# can never point at files being replaced. Keep GDAL/QGIS scratch files outside
# the delivered run directory.
$qgisTemp = Join-Path $repoRoot "backend/.qgis-temp"
New-Item -ItemType Directory -Path $qgisTemp -Force | Out-Null
$env:TEMP = $qgisTemp
$env:TMP = $qgisTemp
$desktopQgisProfile = Join-Path $env:APPDATA "QGIS\QGIS4"
if (Test-Path -LiteralPath $desktopQgisProfile -PathType Container) { $env:QGIS_CUSTOM_CONFIG_PATH = $desktopQgisProfile }
$projectPath = Join-Path $runPath "flood_simulation.qgz"
Write-Host "Preparing QGIS project ..."
& $qgisPython (Join-Path $repoRoot "qgis_tools/refresh_project.py") --output-dir $runPath --project $projectPath
if ($LASTEXITCODE -ne 0) { throw "QGIS project generation failed (exit $LASTEXITCODE). Outputs remain in $runPath." }
if (-not (Test-Path -LiteralPath $projectPath -PathType Leaf) -or (Get-Item -LiteralPath $projectPath).Length -le 0) {
  throw "QGIS project was not created or is empty: $projectPath"
}
$projectPath = [IO.Path]::GetFullPath($projectPath)

$launchUtility = Join-Path $repoRoot "qgis_tools/launch_project.ps1"
try {
  & $launchUtility `
    -QgisInstall $qgisInstall `
    -ProjectPath $projectPath `
    -ScratchDirectory $qgisTemp `
    -LogDirectory $runPath `
    -ProfileConfigPath $desktopQgisProfile
} catch {
  throw "QGIS desktop launch failed. Project and simulation outputs remain at $runPath. $($_.Exception.Message)"
}
Write-Host "Latest project: $projectPath"
Write-Host "Latest simulation outputs: $runPath"
