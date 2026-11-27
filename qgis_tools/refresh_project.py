"""Create/refresh a QGIS project for an existing flood simulation output folder.

Run using the installed PyQGIS runtime, e.g.:
  & 'C:\\Program Files\\QGIS 4.2.3\\bin\\python-qgis.bat' qgis_tools/refresh_project.py
"""

from __future__ import annotations

import argparse
import json
import os
import sqlite3
from pathlib import Path

_desktop_profile = Path(os.environ.get("APPDATA", "")) / "QGIS" / "QGIS4"
if _desktop_profile.is_dir():
    os.environ.setdefault("QGIS_CUSTOM_CONFIG_PATH", str(_desktop_profile))

from osgeo import gdal, ogr, osr
from qgis.core import (
    Qgis,
    QgsApplication,
    QgsColorRampShader,
    QgsCoordinateReferenceSystem,
    QgsProject,
    QgsRasterLayer,
    QgsRasterShader,
    QgsRectangle,
    QgsReferencedRectangle,
    QgsFillSymbol,
    QgsSingleBandPseudoColorRenderer,
    QgsSingleSymbolRenderer,
    QgsVectorLayer,
)
from qgis.PyQt.QtGui import QColor

gdal.UseExceptions()


LOCAL_GRID_WKT = (
    'LOCAL_CS["Synthetic local metre grid (City Disaster Twin)",'
    'LOCAL_DATUM["Synthetic local datum",32767],UNIT["metre",1],'
    'AXIS["Easting",EAST],AXIS["Northing",NORTH]]'
)


def _custom_or_source_crs(raster_path: Path, synthetic_local: bool = False) -> QgsCoordinateReferenceSystem:
    ds = gdal.Open(str(raster_path))
    wkt = ds.GetProjectionRef() if ds else ""
    if wkt and not synthetic_local:
        crs = QgsCoordinateReferenceSystem(wkt)
        if crs.isValid():
            return crs
    crs = QgsCoordinateReferenceSystem()
    if not crs.createFromWkt(LOCAL_GRID_WKT):
        raise RuntimeError("QGIS could not create the synthetic local engineering CRS")
    # QGIS projects serialize a custom CRS reliably by its USER authority id.
    # Register it once in this local QGIS profile; never substitute a fake EPSG.
    db_path = Path(QgsApplication.qgisUserDatabaseFilePath())
    print(f"QGIS user CRS database: {db_path}")
    if db_path.exists():
        with sqlite3.connect(str(db_path)) as db:
            row = db.execute(
                # QGIS versions may leave auth_name/auth_id NULL for custom
                # engineering CRSs even though USER:<srs_id> resolves them.
                # Identify the explicit, unique profile entry by description.
                "SELECT srs_id FROM tbl_srs WHERE description=? ORDER BY srs_id LIMIT 1",
                ("Synthetic local metre grid (City Disaster Twin)",),
            ).fetchone()
        if row:
            saved = QgsCoordinateReferenceSystem(f"USER:{row[0]}")
            if saved.isValid():
                return saved
    name = "Synthetic local metre grid (City Disaster Twin)"
    srs_id = crs.saveAsUserCrs(name)
    if srs_id <= 0:
        # QGIS' UI helper refuses an engineering CRS without a geodetic base.
        # Store its actual WKT as a USER CRS directly; no earth CRS is invented.
        with sqlite3.connect(str(db_path)) as db:
            row = db.execute(
                "SELECT srs_id FROM tbl_srs WHERE description=? ORDER BY srs_id LIMIT 1",
                (name,),
            ).fetchone()
            if row:
                srs_id = int(row[0])
            else:
                srs_id = int(db.execute("SELECT MAX(srs_id) FROM tbl_srs").fetchone()[0] or 99999) + 1
                db.execute(
                    "INSERT INTO tbl_srs (srs_id,description,projection_acronym,ellipsoid_acronym,parameters,srid,auth_name,auth_id,is_geo,deprecated,wkt) "
                    "VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                    (srs_id, name, "local", "NONE", "", 0, "USER", str(srs_id), 0, 0, LOCAL_GRID_WKT),
                )
    saved = QgsCoordinateReferenceSystem(f"USER:{srs_id}")
    if not saved.isValid():
        raise RuntimeError(f"Registered synthetic local CRS could not be reloaded (id={srs_id}, authid=USER:{srs_id}, database={db_path})")
    return saved


def _ramp(layer: QgsRasterLayer, values: list[tuple[float, QColor, str]], mode: int) -> None:
    shader_function = QgsColorRampShader()
    shader_function.setColorRampType(mode)
    items = [QgsColorRampShader.ColorRampItem(value, QColor(color), label) for value, color, label in values]
    shader_function.setColorRampItemList(items)
    shader = QgsRasterShader()
    shader.setRasterShaderFunction(shader_function)
    renderer = QgsSingleBandPseudoColorRenderer(layer.dataProvider(), 1, shader)
    renderer.setClassificationMin(values[0][0])
    renderer.setClassificationMax(values[-1][0])
    layer.setRenderer(renderer)


def _polygonize_geojson(raster_path: Path, geojson_path: Path, kind: str) -> bool:
    source = gdal.Open(str(raster_path))
    projection = source.GetProjectionRef() if source else ""
    if not projection:
        print(f"Skip {geojson_path.name}: raster has local coordinates but no real-world CRS.")
        return False
    source_srs = osr.SpatialReference()
    source_srs.ImportFromWkt(projection)
    source_srs.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
    target_srs = osr.SpatialReference()
    target_srs.ImportFromEPSG(4326)
    target_srs.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
    transform = osr.CoordinateTransformation(source_srs, target_srs)

    mem_driver = ogr.GetDriverByName("Memory")
    mem_ds = mem_driver.CreateDataSource("polygonize")
    mem_layer = mem_ds.CreateLayer("classes", source_srs, ogr.wkbPolygon)
    mem_layer.CreateField(ogr.FieldDefn("class", ogr.OFTInteger))
    gdal.Polygonize(source.GetRasterBand(1), source.GetRasterBand(1).GetMaskBand(), mem_layer, 0, [])

    driver = ogr.GetDriverByName("GeoJSON")
    if geojson_path.exists():
        driver.DeleteDataSource(str(geojson_path))
    out_ds = driver.CreateDataSource(str(geojson_path))
    out_layer = out_ds.CreateLayer(geojson_path.stem, target_srs, ogr.wkbPolygon)
    out_layer.CreateField(ogr.FieldDefn("class", ogr.OFTInteger))
    if kind == "risk":
        out_layer.CreateField(ogr.FieldDefn("class_name", ogr.OFTString))
    for feature in mem_layer:
        value = int(feature.GetField("class"))
        if value == 0:
            continue
        geometry = feature.GetGeometryRef().Clone()
        geometry.Transform(transform)
        target = ogr.Feature(out_layer.GetLayerDefn())
        target.SetField("class", value)
        if kind == "risk":
            target.SetField("class_name", {1: "shallow", 2: "moderate", 3: "deeper"}.get(value, "other"))
        target.SetGeometry(geometry)
        out_layer.CreateFeature(target)
        target = None
    out_ds = None
    mem_ds = None
    source = None
    return True


def refresh(output_dir: Path, project_path: Path | None = None) -> Path:
    output_dir = output_dir.resolve()
    project_path = project_path or output_dir / "flood_simulation.qgz"
    project_path = project_path.resolve()
    terrain = output_dir / "terrain.tif"
    if not terrain.exists():
        raise FileNotFoundError(f"Missing simulation output: {terrain}")

    QgsProject.instance().clear()
    project = QgsProject.instance()
    metadata_path = output_dir / "run_metadata.json"
    metadata = json.loads(metadata_path.read_text(encoding="utf-8")) if metadata_path.exists() else {}
    project.setTitle(f"Flood simulation — {output_dir.name} — scenario dependent")
    project_crs = _custom_or_source_crs(terrain, bool(metadata.get("local_grid_m")))
    project.setCrs(project_crs)
    if metadata.get("local_grid_m") and not project_crs.isValid():
        raise RuntimeError("Synthetic local grid CRS was not valid in the QGIS runtime")

    # Produce vectorized outputs only when the raster has a real projected/geographic CRS.
    _polygonize_geojson(output_dir / "flood_extent.tif", output_dir / "flood_extent.geojson", "extent")
    _polygonize_geojson(output_dir / "preliminary_relative_risk.tif", output_dir / "relative_risk.geojson", "risk")

    specifications: list[tuple[str, Path, bool, str]] = []
    risk_path = output_dir / "preliminary_relative_risk.tif"
    if risk_path.exists():
        specifications.append(("Preliminary relative risk (scenario only)", risk_path, False, "risk"))
    extent_path = output_dir / "flood_extent.tif"
    if extent_path.exists():
        specifications.append(("Flood extent (maximum depth threshold)", extent_path, False, "extent"))
    maximum_path = output_dir / "maximum_depth.tif"
    if maximum_path.exists():
        specifications.append(("Maximum flood depth (m)", maximum_path, True, "depth"))
    snapshot_names = metadata.get("snapshot_files")
    if not isinstance(snapshot_names, list):
        snapshot_names = sorted(p.name for p in output_dir.glob("depth_t*min.tif"))
    for snapshot_name in snapshot_names:
        if Path(snapshot_name).name != snapshot_name:
            raise ValueError(f"Invalid snapshot filename in run metadata: {snapshot_name!r}")
        path = output_dir / snapshot_name
        if not path.exists():
            raise FileNotFoundError(f"Snapshot listed in run metadata is missing: {path}")
        label = path.stem.removeprefix("depth_t").removesuffix("min").replace("p", ".")
        specifications.append((f"Water depth at t={label} minutes (m)", path, False, "depth"))
    specifications.append(("Terrain elevation (m)", terrain, True, "terrain"))
    for name, path, color in (
        ("Flood extent polygons (GeoJSON)", output_dir / "flood_extent.geojson", "22,119,255,100"),
        ("Relative risk polygons (GeoJSON)", output_dir / "relative_risk.geojson", "209,73,91,100"),
    ):
        if path.exists():
            specifications.insert(0, (name, path, False, "vector:" + color))

    layers = []
    max_depth_ds = gdal.Open(str(maximum_path)) if maximum_path.exists() else None
    max_depth = float(max_depth_ds.GetRasterBand(1).ComputeRasterMinMax()[1]) if max_depth_ds else 1.0
    if max_depth <= 0:
        max_depth = 1.0
    for name, path, visible, kind in specifications:
        if kind.startswith("vector:"):
            layer = QgsVectorLayer(str(path), name, "ogr")
            if not layer.isValid():
                raise RuntimeError(f"QGIS could not load vector layer: {path}")
            fill = QgsFillSymbol.createSimple({"color": kind.split(":", 1)[1], "outline_color": "35,45,60,210", "outline_width": "0.2"})
            layer.setRenderer(QgsSingleSymbolRenderer(fill))
            layers.append((layer, visible))
            continue
        layer = QgsRasterLayer(str(path), name, "gdal")
        if not layer.isValid():
            raise RuntimeError(f"QGIS could not load raster layer: {path}")
        # A synthetic source may carry a valid LOCAL_CS WKT while the project
        # uses the registered USER CRS. Assign the same registered definition
        # to every raster so QGIS does not try (and fail) to transform between
        # two equivalent-but-differently-identified local coordinate systems.
        if metadata.get("local_grid_m") or not layer.crs().isValid():
            layer.setCrs(project_crs)
        if metadata.get("local_grid_m") and layer.crs().authid() != project_crs.authid():
            raise RuntimeError(
                f"Layer {name!r} CRS did not match project CRS: "
                f"{layer.crs().authid()!r} != {project_crs.authid()!r}"
            )
        if kind == "risk":
            _ramp(layer, [(0, QColor(0, 0, 0, 0), "No modeled water"), (1, QColor("#44a86b"), "Shallow: <0.10 m"),
                          (2, QColor("#f4d35e"), "Moderate: 0.10–0.30 m"), (3, QColor("#d1495b"), "Deeper: ≥0.30 m")], QgsColorRampShader.Discrete)
        elif kind == "extent":
            _ramp(layer, [(0, QColor(0, 0, 0, 0), "Dry / below threshold"), (1, QColor("#1677ff"), "Wet / above threshold")], QgsColorRampShader.Discrete)
        elif kind == "depth":
            _ramp(layer, [(0, QColor(0, 0, 0, 0), "Dry"), (max_depth * 0.02, QColor("#7dd3fc"), "Shallow depth (m)"),
                          (max_depth * 0.45, QColor("#2563eb"), "Deeper depth (m)"), (max_depth, QColor("#172554"), "Maximum depth (m)")], QgsColorRampShader.Interpolated)
        else:
            terrain_ds = gdal.Open(str(path))
            low, high = terrain_ds.GetRasterBand(1).ComputeRasterMinMax()
            mid = (low + high) / 2
            _ramp(layer, [(low, QColor("#315b3b"), "Lower terrain"), (mid, QColor("#9eae72"), "Mid elevation"),
                          (high, QColor("#e7d8b1"), "Higher terrain")], QgsColorRampShader.Interpolated)
        layers.append((layer, visible))

    root = project.layerTreeRoot()
    extent_union = None
    for index, (layer, visible) in enumerate(layers):
        project.addMapLayer(layer, False)
        node = root.insertLayer(index, layer)
        node.setItemVisibilityChecked(visible)
        if extent_union is None:
            extent_union = layer.extent()
    if extent_union and not extent_union.isEmpty():
        extent_union.grow(max(extent_union.width(), extent_union.height()) * 0.04)
        project.viewSettings().setDefaultViewExtent(QgsReferencedRectangle(extent_union, project_crs))

    project.setFileName(str(project_path))
    if not project.write(str(project_path)):
        raise RuntimeError(f"Could not write QGIS project: {project_path}; QGIS error: {project.error()}")
    # Re-open it immediately so a broken project is not reported as successful.
    project.clear()
    if not project.read(str(project_path)):
        raise RuntimeError(f"Project was written but could not be re-opened: {project_path}")
    print(f"Project CRS: valid={project.crs().isValid()}; authid={project.crs().authid() or 'local/no EPSG'}; name={project.crs().description()}")
    if metadata.get("local_grid_m") and not project.crs().authid().startswith("USER:"):
        raise RuntimeError(f"Synthetic local CRS did not persist consistently: {project.crs().description()}")
    print(f"QGIS project refreshed: {project_path}")
    for node in project.layerTreeRoot().findLayers():
        layer = node.layer()
        print(f"  layer: {layer.name()} — {'visible' if node.isVisible() else 'hidden'}; {'valid' if layer.isValid() else 'INVALID'}")
    invalid_layers = [node.layer().name() for node in project.layerTreeRoot().findLayers() if not node.layer().isValid()]
    if invalid_layers:
        raise RuntimeError(f"Project contains invalid layers after reopening: {invalid_layers}")
    return project_path


def main() -> int:
    parser = argparse.ArgumentParser(description="Create or refresh a local QGIS project for flood simulation rasters")
    parser.add_argument("--output-dir", type=Path, default=Path("outputs/flood_demo"))
    parser.add_argument("--project", type=Path, help="optional .qgz output path")
    args = parser.parse_args()
    app = QgsApplication([], False)
    app.initQgis()
    try:
        refresh(args.output_dir, args.project)
    finally:
        app.exitQgis()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
