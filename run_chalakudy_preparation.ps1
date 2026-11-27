param(
  [string]$QgisInstall = "C:\Program Files\QGIS 4.2.3",
  [switch]$OpenQgis
)

$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"
$repoRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$qgisInstall = [IO.Path]::GetFullPath($QgisInstall)
$qgisBin = Join-Path $qgisInstall "bin"
$outputDir = Join-Path $repoRoot "outputs\chalakudy"
$sourceDir = Join-Path $outputDir "source\copernicus_dem_30m"
$sourceTileName = "Copernicus_DSM_COG_10_N10_00_E076_00_DEM.tif"
$sourceTile = Join-Path $sourceDir $sourceTileName
$sourceUrl = "https://copernicus-dem-30m.s3.amazonaws.com/Copernicus_DSM_COG_10_N10_00_E076_00_DEM/Copernicus_DSM_COG_10_N10_00_E076_00_DEM.tif"
$projectedDem = Join-Path $outputDir "chalakudy_context_utm43n_30m.tif"
$gisDb = Join-Path $outputDir "grassdb"
$grassLocation = Join-Path $gisDb "chalakudy_utm43n"
$grassMapset = Join-Path $grassLocation "PERMANENT"
$temporaryDir = Join-Path $outputDir "tmp"
$grassConfig = Join-Path $outputDir "grass_profile"
$pythonQgis = Join-Path $qgisBin "python-qgis.bat"
$grassLauncher = Join-Path $qgisBin "grass85.bat"
$gdalWarp = Join-Path $qgisBin "gdalwarp.exe"
$gdaldem = Join-Path $qgisBin "gdaldem.exe"
$ogrTools = Join-Path $qgisBin "ogrinfo.exe"

foreach ($required in @($pythonQgis, $grassLauncher, $gdalWarp, $gdaldem)) {
  if (-not (Test-Path -LiteralPath $required -PathType Leaf)) { throw "Required GIS program is missing: $required" }
}
New-Item -ItemType Directory -Path $sourceDir,$outputDir,$gisDb,$temporaryDir,$grassConfig -Force | Out-Null
$env:TEMP = $temporaryDir
$env:TMP = $temporaryDir
$env:GRASS_CONFIG_DIR = $grassConfig

function Invoke-GrassModule {
  param([Parameter(Mandatory=$true)][string]$Module, [string[]]$ModuleArgs = @())
  & $grassLauncher $grassMapset --exec $Module @ModuleArgs
  if ($LASTEXITCODE -ne 0) { throw "GRASS module '$Module' failed with exit code $LASTEXITCODE" }
}

Push-Location $repoRoot
try {
  if (-not (Test-Path -LiteralPath $sourceTile -PathType Leaf)) {
    Write-Host "Downloading public Copernicus GLO-30 tile to local cache..."
    Invoke-WebRequest -Uri $sourceUrl -OutFile $sourceTile -TimeoutSec 300
  }
  if ((Get-Item -LiteralPath $sourceTile).Length -lt 10000000) {
    throw "Cached Copernicus tile is unexpectedly small or incomplete: $sourceTile"
  }
  $sourceHash = (Get-FileHash -LiteralPath $sourceTile -Algorithm SHA256).Hash.ToLowerInvariant()
  $manifest = [ordered]@{
    provider = "Copernicus DEM GLO-30 Public"
    product = "Copernicus Digital Surface Model, 1 arc-second"
    source_url = $sourceUrl
    attribution = "Produced using Copernicus WorldDEM-30 (c) DLR e.V. 2010-2014 and (c) Airbus Defence and Space GmbH 2014-2018, provided under COPERNICUS by the European Union and ESA."
    tile = $sourceTileName
    cache_bytes = (Get-Item -LiteralPath $sourceTile).Length
    sha256 = $sourceHash
    retrieved_or_verified_local = [DateTime]::Now.ToString("yyyy-MM-dd HH:mm:ss zzz")
    horizontal_crs = "EPSG:4326"
    vertical_reference = "EGM2008 (EPSG:3855), product documentation"
    limitation = "DSM, not bare-earth; includes buildings and vegetation; 30 m is not street/drain resolution."
  }
  $manifestJson = $manifest | ConvertTo-Json -Depth 5
  Set-Content -LiteralPath (Join-Path $sourceDir "source_manifest.json") -Value $manifestJson -Encoding UTF8

  $gdalInfo = & (Join-Path $qgisBin "gdalinfo.exe") $sourceTile 2>&1
  if ($LASTEXITCODE -ne 0 -or ($gdalInfo -join "`n") -notmatch "Size is 3600, 3600") {
    throw "Cached Copernicus tile failed GDAL integrity/coverage inspection: $sourceTile"
  }

  Write-Host "Warping local terrain context to EPSG:32643 at 30 m..."
  & $gdalWarp -overwrite -t_srs EPSG:32643 -te_srs EPSG:4326 -te 76.19 10.17 76.48 10.43 -tr 30 30 -r bilinear -dstnodata -9999 -co COMPRESS=DEFLATE -co TILED=YES $sourceTile $projectedDem
  if ($LASTEXITCODE -ne 0) { throw "gdalwarp failed with exit code $LASTEXITCODE" }

  if (-not (Test-Path -LiteralPath (Join-Path $grassMapset "DEFAULT_WIND"))) {
    Write-Host "Creating local GRASS 8.5 project in EPSG:32643..."
    & $grassLauncher -c EPSG:32643 -e $grassLocation
    if ($LASTEXITCODE -ne 0) { throw "Could not create GRASS location: $grassLocation" }
  }

  Write-Host "Importing and conditioning DEM; deriving D8 flow accumulation and stream network..."
  Invoke-GrassModule -Module "r.in.gdal" -ModuleArgs @("input=$projectedDem", "output=dem_raw", "--overwrite")
  Invoke-GrassModule -Module "g.region" -ModuleArgs @("raster=dem_raw")
  Invoke-GrassModule -Module "r.fill.dir" -ModuleArgs @("input=dem_raw", "output=dem_conditioned", "direction=fill_direction", "areas=fill_areas", "--overwrite")
  Invoke-GrassModule -Module "r.watershed" -ModuleArgs @("-s", "elevation=dem_conditioned", "threshold=300", "accumulation=flow_accumulation", "drainage=drainage_direction", "stream=stream_network", "memory=512", "--overwrite")

  $exports = @(
    @("dem_raw", "dem_raw_utm43n_30m.tif", "Float32", "-9999"),
    @("dem_conditioned", "dem_conditioned_utm43n_30m.tif", "Float32", "-9999"),
    @("fill_areas", "dem_fill_areas.tif", "Int32", "2147483647"),
    @("flow_accumulation", "flow_accumulation_cells.tif", "Float64", "-9999"),
    @("drainage_direction", "drainage_direction.tif", "Int32", "2147483647"),
    @("stream_network", "dem_derived_stream_network.tif", "Int32", "2147483647")
  )
  foreach ($item in $exports) {
    $target = Join-Path $outputDir $item[1]
    Invoke-GrassModule -Module "r.out.gdal" -ModuleArgs @("-c", "input=$($item[0])", "output=$target", "format=GTiff", "type=$($item[2])", "nodata=$($item[3])", "createopt=COMPRESS=DEFLATE,TILED=YES", "--overwrite")
  }
  & $gdaldem hillshade (Join-Path $outputDir "dem_raw_utm43n_30m.tif") (Join-Path $outputDir "hillshade_utm43n.tif") -compute_edges -z 1 -co COMPRESS=DEFLATE -co TILED=YES
  if ($LASTEXITCODE -ne 0) { throw "gdaldem hillshade failed with exit code $LASTEXITCODE" }

  Invoke-GrassModule -Module "r.to.vect" -ModuleArgs @("input=stream_network", "output=derived_stream_lines", "type=line", "--overwrite")
  $nativeStreams = Join-Path $outputDir "dem_derived_stream_network.geojson"
  Invoke-GrassModule -Module "v.out.ogr" -ModuleArgs @("input=derived_stream_lines", "output=$nativeStreams", "format=GeoJSON", "--overwrite")

  Write-Host "Identifying provisional review candidates from the DEM-derived network..."
  & $pythonQgis (Join-Path $repoRoot "qgis_tools\analyze_chalakudy_candidates.py") --output-dir $outputDir
  if ($LASTEXITCODE -ne 0) { throw "Candidate analysis failed with exit code $LASTEXITCODE" }
  $candidateReview = Get-Content -LiteralPath (Join-Path $outputDir "candidate_outlets.json") -Raw | ConvertFrom-Json
  foreach ($candidate in $candidateReview.candidates) {
    $grassName = "catchment_$($candidate.candidate_id)"
    $outputRaster = Join-Path $outputDir "candidate_$($candidate.candidate_id).tif"
    $coordinates = "{0},{1}" -f $candidate.projected_x_m,$candidate.projected_y_m
    Invoke-GrassModule -Module "r.water.outlet" -ModuleArgs @("input=drainage_direction", "output=$grassName", "coordinates=$coordinates", "--overwrite")
    Invoke-GrassModule -Module "r.out.gdal" -ModuleArgs @("-c", "input=$grassName", "output=$outputRaster", "format=GTiff", "type=Byte", "nodata=255", "createopt=COMPRESS=DEFLATE,TILED=YES", "--overwrite")
  }

  Write-Host "Building and reopening the QGIS candidate-review project..."
  & $pythonQgis (Join-Path $repoRoot "qgis_tools\create_chalakudy_review_project.py") --output-dir $outputDir
  if ($LASTEXITCODE -ne 0) { throw "QGIS project generation failed with exit code $LASTEXITCODE" }
  & $pythonQgis (Join-Path $repoRoot "qgis_tools\export_chalakudy_preview.py") --project (Join-Path $outputDir "chalakudy_candidate_review.qgz") --output (Join-Path $outputDir "chalakudy_candidate_review.png")
  if ($LASTEXITCODE -ne 0) { throw "Static map preview export failed with exit code $LASTEXITCODE" }
  $projectPath = Join-Path $outputDir "chalakudy_candidate_review.qgz"
  if (-not (Test-Path -LiteralPath $projectPath -PathType Leaf) -or (Get-Item -LiteralPath $projectPath).Length -le 0) {
    throw "QGIS project was not generated: $projectPath"
  }

  Write-Host "Candidate catchments and QGIS project are ready. The flood solver was not run."
  Write-Host "Project: $projectPath"
  Write-Host "Review metadata: $(Join-Path $outputDir 'catchment_review_metadata.json')"
  if ($OpenQgis) {
    & (Join-Path $repoRoot "qgis_tools\launch_project.ps1") -QgisInstall $qgisInstall -ProjectPath $projectPath -ScratchDirectory $temporaryDir -LogDirectory (Join-Path $outputDir "qgis_launch")
    if ($LASTEXITCODE -ne 0) { throw "QGIS desktop launch verification failed with exit code $LASTEXITCODE" }
  }
} finally {
  Pop-Location
}
