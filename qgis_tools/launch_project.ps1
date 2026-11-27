param(
  [Parameter(Mandatory = $true)][string]$QgisInstall,
  [Parameter(Mandatory = $true)][string]$ProjectPath,
  [Parameter(Mandatory = $true)][string]$ScratchDirectory,
  [Parameter(Mandatory = $true)][string]$LogDirectory,
  [string]$ProfileConfigPath = "",
  [int]$TimeoutSeconds = 100
)

$ErrorActionPreference = "Stop"
$QgisInstall = [IO.Path]::GetFullPath($QgisInstall)
$ProjectPath = [IO.Path]::GetFullPath($ProjectPath)
$ScratchDirectory = [IO.Path]::GetFullPath($ScratchDirectory)
$LogDirectory = [IO.Path]::GetFullPath($LogDirectory)
$qgisExe = Join-Path $QgisInstall "bin/qgis-bin.exe"
$qgisLauncher = Join-Path $QgisInstall "bin/qgis.bat"

foreach ($path in @($qgisExe, $qgisLauncher)) {
  if (-not (Test-Path -LiteralPath $path -PathType Leaf)) { throw "Required QGIS launch file is missing: $path" }
}
if (-not (Test-Path -LiteralPath $ProjectPath -PathType Leaf) -or (Get-Item -LiteralPath $ProjectPath).Length -le 0) {
  throw "QGIS project is missing or empty: $ProjectPath"
}
New-Item -ItemType Directory -Path $ScratchDirectory -Force | Out-Null
New-Item -ItemType Directory -Path $LogDirectory -Force | Out-Null

$runId = [Guid]::NewGuid().ToString("N")
$receiptPath = Join-Path $LogDirectory "qgis_open_receipt.json"
$launchCodePath = Join-Path $ScratchDirectory "verify_project_$runId.py"
$logPath = Join-Path $LogDirectory "qgis_launch.log"
$launchInfoPath = Join-Path $LogDirectory "qgis_launch.json"
Remove-Item -LiteralPath $receiptPath -Force -ErrorAction SilentlyContinue

$projectB64 = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($ProjectPath))
$receiptB64 = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($receiptPath))
$launchCode = @'
import base64, json, os, time
from pathlib import Path
from qgis.core import QgsProject, Qgis
from qgis.PyQt.QtCore import QTimer

expected = base64.b64decode("__PROJECT_B64__").decode("utf-8")
receipt = Path(base64.b64decode("__RECEIPT_B64__").decode("utf-8"))
started = time.time()

def poll_project():
    project = QgsProject.instance()
    actual = project.fileName()
    actual_norm = os.path.normcase(os.path.abspath(actual)) if actual else ""
    expected_norm = os.path.normcase(os.path.abspath(expected))
    layers = [{"name": layer.name(), "valid": layer.isValid()} for layer in project.mapLayers().values()]
    invalid = [layer["name"] for layer in layers if not layer["valid"]]
    if actual_norm == expected_norm:
        receipt.write_text(json.dumps({
            "expected_project": expected,
            "opened_project": actual,
            "exact_path_match": True,
            "qgis_version": Qgis.QGIS_VERSION,
            "layers": layers,
            "invalid_layers": invalid,
        }, indent=2), encoding="utf-8")
    elif time.time() - started < 120:
        QTimer.singleShot(500, poll_project)
    else:
        receipt.write_text(json.dumps({
            "expected_project": expected,
            "opened_project": actual,
            "exact_path_match": False,
            "layers": layers,
            "invalid_layers": invalid,
            "error": "QGIS did not load the requested project path before timeout",
        }, indent=2), encoding="utf-8")

QTimer.singleShot(1000, poll_project)
'@.Replace("__PROJECT_B64__", $projectB64).Replace("__RECEIPT_B64__", $receiptB64)
Set-Content -LiteralPath $launchCodePath -Value $launchCode -Encoding UTF8

$qgisArgs = @("--project", $ProjectPath, "--code", $launchCodePath)
$existingProcesses = @(Get-Process -Name "qgis-bin" -ErrorAction SilentlyContinue | ForEach-Object {
  [ordered]@{ pid = $_.Id; executable = $_.Path; title = $_.MainWindowTitle; started = $_.StartTime.ToString("o") }
})
$qgisLogRecord = [ordered]@{
  executable = $qgisExe
  launcher = $qgisLauncher
  project = $ProjectPath
  arguments = $qgisArgs
  existing_processes = $existingProcesses
  launch_started_utc = [DateTime]::UtcNow.ToString("o")
  receipt = $receiptPath
  log = $logPath
}
$qgisLogRecord | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath $launchInfoPath -Encoding UTF8
@("QGIS executable: $qgisExe", "Project: $ProjectPath", "Arguments: $($qgisArgs -join ' ')", "Existing QGIS process count: $($existingProcesses.Count)") |
  Set-Content -LiteralPath $logPath -Encoding UTF8

try {
  Write-Host "QGIS executable: $qgisExe"
  Write-Host "Project: $ProjectPath"
  Write-Host "Arguments: --project `"$ProjectPath`" --code `"$launchCodePath`""
  if ($existingProcesses.Count) {
    Write-Host "Existing QGIS process(es) left running: $(($existingProcesses | ForEach-Object { $_.pid }) -join ', ')"
  } else {
    Write-Host "No existing QGIS process was running."
  }
  $env:TEMP = $ScratchDirectory
  $env:TMP = $ScratchDirectory
  if ($ProfileConfigPath) { $env:QGIS_CUSTOM_CONFIG_PATH = $ProfileConfigPath }
  $quotedProject = '"' + $ProjectPath + '"'
  $quotedCode = '"' + $launchCodePath + '"'
  $launcherArgs = @("--project", $quotedProject, "--code", $quotedCode)
  $launcherProcess = Start-Process -FilePath $qgisLauncher -ArgumentList $launcherArgs -WorkingDirectory $QgisInstall -WindowStyle Normal -PassThru
  $qgisLogRecord.launcher_pid = $launcherProcess.Id
  $qgisLogRecord.launcher_arguments = $launcherArgs
  $qgisLogRecord | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath $launchInfoPath -Encoding UTF8
  Add-Content -LiteralPath $logPath -Value "Launcher command: $qgisLauncher $($launcherArgs -join ' ')"
  Write-Host "QGIS launcher command started (launcher PID $($launcherProcess.Id)); waiting for QGIS to report the opened project."
} catch {
  $message = "Could not start QGIS launcher: $($_.Exception.Message)"
  Add-Content -LiteralPath $logPath -Value $message
  $qgisLogRecord.launch_error = $message
  $qgisLogRecord | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath $launchInfoPath -Encoding UTF8
  throw $message
}

$deadline = (Get-Date).AddSeconds($TimeoutSeconds)
while (-not (Test-Path -LiteralPath $receiptPath) -and (Get-Date) -lt $deadline) { Start-Sleep -Milliseconds 500 }
if (-not (Test-Path -LiteralPath $receiptPath)) {
  $message = "No in-QGIS project receipt arrived within $TimeoutSeconds seconds."
  Add-Content -LiteralPath $logPath -Value $message
  $qgisLogRecord.launch_error = $message
  $qgisLogRecord | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath $launchInfoPath -Encoding UTF8
  throw "$message The project is ready at $ProjectPath; inspect $logPath and $launchInfoPath."
}

$receipt = Get-Content -LiteralPath $receiptPath -Raw | ConvertFrom-Json
$qgisLogRecord.open_receipt = $receipt
$qgisLogRecord | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath $launchInfoPath -Encoding UTF8
Add-Content -LiteralPath $logPath -Value ("Opened project: {0}; exact path match: {1}; invalid layers: {2}" -f $receipt.opened_project, $receipt.exact_path_match, ($receipt.invalid_layers -join ', '))
if (-not $receipt.exact_path_match) { throw "QGIS opened '$($receipt.opened_project)' instead of '$ProjectPath'. See $launchInfoPath." }
if ($receipt.invalid_layers.Count -gt 0) { throw "QGIS opened the expected project but has invalid layers: $($receipt.invalid_layers -join ', '). See $launchInfoPath." }

Write-Host "QGIS reported the exact requested project path and $($receipt.layers.Count) valid layer(s)."
Write-Host "Launch log: $logPath"
Write-Host "Launch record: $launchInfoPath"
