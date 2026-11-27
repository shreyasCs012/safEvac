# QGIS Desktop Workflow

## Separation

The flood engine (`backend/floodsim`) imports NumPy and Pillow only. It reads and writes the single-band GeoTIFF format directly and runs while QGIS is closed or absent. PyQGIS project generation is in `qgis_tools/refresh_project.py`; desktop launch and open verification are in `qgis_tools/launch_project.ps1`.

The installed QGIS runtime is QGIS 4.2.3 with bundled Python 3.12 and GDAL 3.13. The system Python does not import `qgis`, so project work uses the installed `python-qgis.bat`.

## Run and open automatically

Run `.\run_flood_demo.ps1` from the repository root. It creates a new immutable folder under `outputs/flood_demo/run_<timestamp>`, runs the simulation, checks its outputs, refreshes `flood_simulation.qgz`, and launches the installed QGIS desktop with that exact absolute project path. Existing QGIS processes are inspected and left running.

The wrapper waits for an in-QGIS `--code` callback to report the opened project path and the validity of every layer. A process ID or window title alone is not treated as proof. Each run folder records the executable, command arguments, pre-existing QGIS processes, and receipt in `qgis_launch.json`, `qgis_launch.log`, and `qgis_open_receipt.json`.

To test launching an existing project without rerunning the simulation:

```powershell
& .\qgis_tools\launch_project.ps1 `
  -QgisInstall 'C:\Program Files\QGIS 4.2.3' `
  -ProjectPath '.\outputs\flood_demo\run_<timestamp>\flood_simulation.qgz' `
  -ScratchDirectory '.\backend\.qgis-temp' `
  -LogDirectory '.\outputs\flood_demo\run_<timestamp>' `
  -ProfileConfigPath "$env:APPDATA\QGIS\QGIS4"
```

For backend-only work, use `python backend/run_flood_demo.py --output-dir <folder>`; QGIS is not required. To rebuild a project manually, call the installed `python-qgis.bat` with `qgis_tools/refresh_project.py`. The builder reopens the saved project and fails if any layer is invalid. QGIS documents `--project` to load a project and `--code` to execute a Python file at startup.

## Layers and styles

- Maximum flood depth: transparent dry cells and blue depth ramp; visible over terrain on open.
- Terrain: muted green-to-tan elevation ramp; visible as the background.
- Preliminary relative risk: transparent dry cells, green shallow, yellow moderate, red deeper; hidden initially.
- Flood extent and time snapshots: separate, switchable layers; hidden initially.
- GeoJSON extent/risk polygons are exported only where the source raster has a real CRS. Synthetic local coordinates are not written as GeoJSON.
- A `flood_progression.gif` is saved in each run folder for viewing outside QGIS.

## Spatial reference

Real projected DEM outputs preserve their affine grid and EPSG code. The bundled fixture uses a synthetic local metric engineering grid with no earth location and no EPSG code. QGIS registers that engineering CRS in its user profile and uses the same `USER` CRS for project and raster layers. It must not be overlaid on a real map or interpreted as Bengaluru geography.

The installed desktop executable is `C:\Program Files\QGIS 4.2.3\bin\qgis-bin.exe`; its `qgis.bat` launcher configures the OSGeo4W and Qt environment. The wrapper discovers the installation rather than assuming a fixed system Python setup.
