"""Create a styled QGIS review project for the provisional Chalakudy catchments.

Run with the installed QGIS Python runtime:
  python-qgis.bat qgis_tools/create_chalakudy_review_project.py

This utility only prepares GIS review products. It never imports or invokes the
flood solver.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from osgeo import gdal, ogr, osr
from qgis.core import (
    Qgis,
    QgsApplication,
    QgsCategorizedSymbolRenderer,
    QgsColorRampShader,
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsFillSymbol,
    QgsLineSymbol,
    QgsMarkerSymbol,
    QgsPalLayerSettings,
    QgsProject,
    QgsRasterLayer,
    QgsRasterShader,
    QgsRectangle,
    QgsReferencedRectangle,
    QgsSingleBandPseudoColorRenderer,
    QgsSingleSymbolRenderer,
    QgsTextBufferSettings,
    QgsTextFormat,
    QgsVectorLayer,
    QgsVectorLayerSimpleLabeling,
    QgsRendererCategory,
)
from qgis.PyQt.QtGui import QColor, QFont


gdal.UseExceptions()
ogr.UseExceptions()

ROOT = Path(__file__).resolve().parents[1]
WGS84 = osr.SpatialReference()
WGS84.ImportFromEPSG(4326)
WGS84.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)


def _create_geojson(path: Path, layer_name: str, geometry_type: int) -> tuple[ogr.DataSource, ogr.Layer]:
    driver = ogr.GetDriverByName("GeoJSON")
    if path.exists():
        path.unlink()
    datasource = driver.CreateDataSource(str(path))
    if datasource is None:
        raise RuntimeError(f"Could not create GeoJSON: {path}")
    layer = datasource.CreateLayer(layer_name, WGS84, geometry_type, options=["RFC7946=YES"])
    return datasource, layer


def _field(layer: ogr.Layer, name: str, field_type: int, width: int | None = None) -> None:
    definition = ogr.FieldDefn(name, field_type)
    if width:
        definition.SetWidth(width)
    if layer.CreateField(definition) != 0:
        raise RuntimeError(f"Could not create field {name!r}")


def _write_points(output_dir: Path, review: dict, study_area: dict) -> tuple[Path, Path]:
    points_path = output_dir / "candidate_outlets.geojson"
    data, layer = _create_geojson(points_path, "candidate_outlets", ogr.wkbPoint)
    for name, field_type in (
        ("candidate_id", ogr.OFTString),
        ("area_est_km2", ogr.OFTReal),
        ("segment_id", ogr.OFTInteger),
        ("distance_m", ogr.OFTReal),
        ("accepted", ogr.OFTInteger),
        ("status", ogr.OFTString),
    ):
        _field(layer, name, field_type, 40 if field_type == ogr.OFTString else None)
    for candidate in review["candidates"]:
        feature = ogr.Feature(layer.GetLayerDefn())
        feature.SetField("candidate_id", candidate["candidate_id"])
        feature.SetField("area_est_km2", candidate["estimated_upstream_area_km2"])
        feature.SetField("segment_id", candidate["dem_stream_segment_id"])
        feature.SetField("distance_m", candidate["distance_from_reference_m"])
        feature.SetField("accepted", 0)
        feature.SetField("status", "provisional; DEM-derived")
        feature.SetGeometry(ogr.CreateGeometryFromWkt(
            f"POINT ({candidate['longitude']} {candidate['latitude']})"
        ))
        layer.CreateFeature(feature)
        feature = None
    data = None

    reference_path = output_dir / "study_area_reference.geojson"
    data, layer = _create_geojson(reference_path, "study_area_reference", ogr.wkbPoint)
    _field(layer, "name", ogr.OFTString, 40)
    _field(layer, "role", ogr.OFTString, 120)
    feature = ogr.Feature(layer.GetLayerDefn())
    feature.SetField("name", "Chalakudy reference")
    feature.SetField("role", "Search anchor only; not an outlet or boundary")
    feature.SetGeometry(ogr.CreateGeometryFromWkt(
        f"POINT ({study_area['longitude']} {study_area['latitude']})"
    ))
    layer.CreateFeature(feature)
    data = None
    return points_path, reference_path


def _polygonize_candidate(output_dir: Path, candidate: dict, raster_path: Path) -> tuple[Path, float, int, bool]:
    source = gdal.Open(str(raster_path), gdal.GA_ReadOnly)
    if source is None:
        raise RuntimeError(f"Could not open candidate catchment raster: {raster_path}")
    band = source.GetRasterBand(1)
    values = band.ReadAsArray()
    nodata = band.GetNoDataValue()
    inside = values == 1
    if nodata is not None:
        inside &= values != nodata
    cell_count = int(np.count_nonzero(inside))
    if cell_count == 0:
        raise RuntimeError(f"Catchment raster is empty: {raster_path}")
    gt = source.GetGeoTransform()
    pixel_area = abs(gt[1] * gt[5])
    area_km2 = cell_count * pixel_area / 1_000_000
    rows, cols = np.where(inside)
    touches_edge = bool(
        rows.min() == 0 or cols.min() == 0
        or rows.max() == values.shape[0] - 1 or cols.max() == values.shape[1] - 1
    )
    if touches_edge:
        raise RuntimeError(f"Catchment {candidate['candidate_id']} touches the DEM crop edge; enlarge the terrain context")

    source_srs = osr.SpatialReference()
    source_srs.ImportFromWkt(source.GetProjection())
    source_srs.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
    transform = osr.CoordinateTransformation(source_srs, WGS84)
    memory = ogr.GetDriverByName("MEM").CreateDataSource("")
    memory_layer = memory.CreateLayer("polygons", source_srs, ogr.wkbPolygon)
    _field(memory_layer, "class", ogr.OFTInteger)
    gdal.Polygonize(band, band.GetMaskBand(), memory_layer, 0, [])

    output_path = output_dir / f"catchment_{candidate['candidate_id']}.geojson"
    output, output_layer = _create_geojson(output_path, f"catchment_{candidate['candidate_id']}", ogr.wkbUnknown)
    _field(output_layer, "candidate_id", ogr.OFTString, 16)
    _field(output_layer, "area_km2", ogr.OFTReal)
    _field(output_layer, "grid_cells", ogr.OFTInteger)
    _field(output_layer, "status", ogr.OFTString, 60)
    for source_feature in memory_layer:
        if source_feature.GetField("class") != 1:
            continue
        geometry = source_feature.GetGeometryRef().Clone()
        geometry.Transform(transform)
        target = ogr.Feature(output_layer.GetLayerDefn())
        target.SetField("candidate_id", candidate["candidate_id"])
        target.SetField("area_km2", area_km2)
        target.SetField("grid_cells", cell_count)
        target.SetField("status", "provisional; DEM-derived only")
        target.SetGeometry(geometry)
        output_layer.CreateFeature(target)
        target = None
    output = None
    memory = None
    source = None
    return output_path, area_km2, cell_count, touches_edge


def _set_ramp(layer: QgsRasterLayer, items: list[tuple[float, str, str]], ramp_type: int) -> None:
    shader_function = QgsColorRampShader()
    shader_function.setColorRampType(ramp_type)
    shader_function.setColorRampItemList([
        QgsColorRampShader.ColorRampItem(value, QColor(color), label)
        for value, color, label in items
    ])
    shader = QgsRasterShader()
    shader.setRasterShaderFunction(shader_function)
    renderer = QgsSingleBandPseudoColorRenderer(layer.dataProvider(), 1, shader)
    renderer.setClassificationMin(items[0][0])
    renderer.setClassificationMax(items[-1][0])
    layer.setRenderer(renderer)


def _add_raster(project: QgsProject, group, path: Path, name: str, visible: bool,
                renderer_kind: str | None = None) -> QgsRasterLayer:
    layer = QgsRasterLayer(str(path), name, "gdal")
    if not layer.isValid():
        raise RuntimeError(f"Invalid raster layer: {path}")
    if renderer_kind == "elevation":
        dataset = gdal.Open(str(path))
        band = dataset.GetRasterBand(1)
        low, high = band.ComputeRasterMinMax()
        dataset = None
        middle = low + (high - low) * 0.45
        _set_ramp(layer, [
            (low, "#285943", f"{low:.0f} m"),
            (middle, "#a5ad77", f"{middle:.0f} m"),
            (high, "#eee2c6", f"{high:.0f} m"),
        ], QgsColorRampShader.Interpolated)
    project.addMapLayer(layer, False)
    node = group.addLayer(layer)
    node.setItemVisibilityChecked(visible)
    return layer


def _add_vector(project: QgsProject, group, path: Path, name: str, visible: bool):
    layer = QgsVectorLayer(str(path), name, "ogr")
    if not layer.isValid():
        raise RuntimeError(f"Invalid vector layer: {path}")
    project.addMapLayer(layer, False)
    node = group.addLayer(layer)
    node.setItemVisibilityChecked(visible)
    return layer


def _create_project(output_dir: Path, candidate_layers: dict[str, Path], points_path: Path,
                    reference_path: Path, stream_path: Path, review: dict) -> Path:
    project = QgsProject.instance()
    project.clear()
    project.setTitle("Chalakudy — provisional terrain catchment review")
    project.setCrs(QgsCoordinateReferenceSystem("EPSG:32643"))
    try:
        project.setFilePathStorage(Qgis.FilePathType.Relative)
    except (AttributeError, TypeError):
        pass
    project_metadata = project.metadata()
    project_metadata.setTitle("Chalakudy candidate catchment review")
    project_metadata.setAbstract(
        "Preliminary terrain-only catchment candidates from Copernicus GLO-30 DSM. "
        "Candidate boundaries and outlets are provisional and are not validated drainage infrastructure. "
        "No flood simulation or solver run is included."
    )
    project.setMetadata(project_metadata)

    root = project.layerTreeRoot()
    candidate_group = root.addGroup("Candidate outlets and catchments (provisional)")
    derived_group = root.addGroup("DEM-derived hydrology (not surveyed drainage)")
    terrain_group = root.addGroup("Terrain — Copernicus GLO-30 DSM")

    candidate_layers_qgis = {}
    colors = {"C1": "#d1495b", "C2": "#ed8b00", "C3": "#8a5cf6"}
    fill_colors = {"C1": "209,73,91", "C2": "237,139,0", "C3": "138,92,246"}
    review_by_id = {candidate["candidate_id"]: candidate for candidate in review["candidates"]}
    for candidate_id, path in candidate_layers.items():
        area = review_by_id[candidate_id]["estimated_upstream_area_km2"]
        layer = _add_vector(
            project, candidate_group, path,
            f"{candidate_id} catchment — {area:.3f} km²; provisional",
            candidate_id == "C1",
        )
        fill = QgsFillSymbol.createSimple({
            "color": f"{fill_colors[candidate_id]},40",
            "outline_color": f"{fill_colors[candidate_id]},255",
            "outline_width": "0.8" if candidate_id == "C1" else "0.55",
            "outline_style": "solid" if candidate_id == "C1" else "dash",
        })
        layer.setRenderer(QgsSingleSymbolRenderer(fill))
        candidate_layers_qgis[candidate_id] = layer

    point_layer = _add_vector(project, candidate_group, points_path,
                              "Candidate outlets C1–C3 — DEM-derived review points", True)
    categories = []
    for candidate_id, color in colors.items():
        marker = QgsMarkerSymbol.createSimple({
            "name": "diamond",
            "color": color,
            "outline_color": "25,35,45,255",
            "outline_width": "0.25",
            "size": "3.3",
        })
        categories.append(QgsRendererCategory(candidate_id, marker, candidate_id))
    point_layer.setRenderer(QgsCategorizedSymbolRenderer("candidate_id", categories))
    label_settings = QgsPalLayerSettings()
    label_settings.fieldName = "candidate_id"
    label_format = QgsTextFormat()
    label_font = QFont("Segoe UI", 10)
    label_font.setBold(True)
    label_format.setFont(label_font)
    label_format.setSize(10)
    label_format.setColor(QColor("#182230"))
    label_buffer = QgsTextBufferSettings()
    label_buffer.setEnabled(True)
    label_buffer.setSize(0.8)
    label_buffer.setColor(QColor(255, 255, 255, 235))
    label_format.setBuffer(label_buffer)
    label_settings.setFormat(label_format)
    point_layer.setLabeling(QgsVectorLayerSimpleLabeling(label_settings))
    point_layer.setLabelsEnabled(True)

    reference_layer = _add_vector(project, candidate_group, reference_path,
                                  "Chalakudy reference location — search anchor only", True)
    reference_marker = QgsMarkerSymbol.createSimple({
        "name": "cross2", "color": "#202a35", "outline_color": "#ffffff",
        "outline_width": "0.5", "size": "3.4",
    })
    reference_layer.setRenderer(QgsSingleSymbolRenderer(reference_marker))

    streams = _add_vector(project, derived_group, stream_path,
                          "Terrain-derived flow lines — GRASS r.watershed", True)
    streams.setRenderer(QgsSingleSymbolRenderer(QgsLineSymbol.createSimple({
        "line_color": "28,126,181,225", "line_width": "0.35",
    })))
    for filename, label in (
        ("flow_accumulation_cells.tif", "Flow accumulation (upstream cells; hidden)"),
        ("drainage_direction.tif", "D8 drainage direction (hidden)"),
        ("dem_fill_areas.tif", "r.fill.dir adjustment areas (hidden)"),
        ("dem_conditioned_utm43n_30m.tif", "Hydrologically conditioned DEM (hidden)"),
    ):
        _add_raster(project, derived_group, output_dir / filename, label, False)

    _add_raster(project, terrain_group, output_dir / "hillshade_utm43n.tif",
                "Terrain hillshade — 30 m context", True)
    elevation = _add_raster(project, terrain_group, output_dir / "dem_raw_utm43n_30m.tif",
                            "Copernicus GLO-30 source DSM — elevation (m)", True, "elevation")
    elevation.setOpacity(0.42)

    project_path = output_dir / "chalakudy_candidate_review.qgz"
    project.setFileName(str(project_path))
    # Frame all outlet candidates and the study anchor without zooming out to
    # the full 30 km DEM context.
    extent = None
    for layer in [*candidate_layers_qgis.values(), point_layer, reference_layer]:
        transform = QgsCoordinateTransform(layer.crs(), project.crs(), project)
        layer_extent = transform.transformBoundingBox(layer.extent())
        if extent is None:
            extent = QgsRectangle(layer_extent)
        else:
            extent.combineExtentWith(layer_extent)
    if extent is None or extent.isEmpty():
        raise RuntimeError("Could not calculate a QGIS extent for the candidate layers")
    extent.grow(max(1000.0, max(extent.width(), extent.height()) * 0.22))
    project.viewSettings().setDefaultViewExtent(QgsReferencedRectangle(extent, project.crs()))

    if not project.write(str(project_path)):
        raise RuntimeError(f"Could not write QGIS project: {project_path}; {project.error()}")
    project.clear()
    if not project.read(str(project_path)):
        raise RuntimeError(f"QGIS project could not be reopened: {project_path}")
    invalid = [layer.name() for layer in project.mapLayers().values() if not layer.isValid()]
    if invalid:
        raise RuntimeError(f"Invalid layers after project reopen: {invalid}")
    if project.crs().authid() != "EPSG:32643":
        raise RuntimeError(f"Unexpected project CRS after reopen: {project.crs().authid()}")
    visibility = {
        node.layer().name(): node.isVisible()
        for node in project.layerTreeRoot().findLayers()
    }
    required_visible = (
        "C1 catchment",
        "Candidate outlets C1–C3",
        "Terrain-derived flow lines",
        "Terrain hillshade",
        "Copernicus GLO-30 source DSM",
    )
    for prefix in required_visible:
        if not any(name.startswith(prefix) and is_visible for name, is_visible in visibility.items()):
            raise RuntimeError(f"Expected project layer is not visible on open: {prefix}")
    print(f"QGIS project reopened with {len(project.mapLayers())} valid layers: {project_path}")
    return project_path


def build(output_dir: Path) -> Path:
    output_dir = output_dir.resolve()
    review_path = output_dir / "candidate_outlets.json"
    if not review_path.is_file():
        raise FileNotFoundError(f"Run analyze_chalakudy_candidates.py first: {review_path}")
    review = json.loads(review_path.read_text(encoding="utf-8"))
    review["processing"] = {
        "dem_conditioning": "GRASS r.fill.dir depression filling; unresolved-area raster retained for inspection",
        "flow_routing": "GRASS r.watershed single-flow-direction (D8) mode; stream threshold=300 cells",
        "candidate_delineation": "GRASS r.water.outlet at each review candidate cell",
        "flood_solver_invoked": False,
        "real_geographical_flood_simulation_invoked": False,
    }
    study_area = review["reference_location"]

    candidate_layers: dict[str, Path] = {}
    results = []
    for candidate in review["candidates"]:
        candidate_id = candidate["candidate_id"]
        raster_path = output_dir / f"candidate_{candidate_id}.tif"
        if not raster_path.is_file():
            raise FileNotFoundError(f"Missing GRASS outlet basin raster: {raster_path}")
        vector_path, area_km2, cells, touches_edge = _polygonize_candidate(output_dir, candidate, raster_path)
        candidate_layers[candidate_id] = vector_path
        results.append({
            **candidate,
            "delineated_area_km2": area_km2,
            "delineated_grid_cells": cells,
            "catchment_touches_dem_edge": touches_edge,
            "accepted": False,
            "status": "provisional review candidate; no drainage/field validation",
            "catchment_geojson": vector_path.name,
        })

    points_path, reference_path = _write_points(output_dir, review, study_area)
    streams_native = output_dir / "dem_derived_stream_network.geojson"
    streams_wgs84 = output_dir / "dem_derived_stream_network_wgs84.geojson"
    if not streams_native.is_file():
        raise FileNotFoundError(f"Missing DEM-derived stream vector: {streams_native}")
    if streams_wgs84.exists():
        streams_wgs84.unlink()
    vector_options = gdal.VectorTranslateOptions(format="GeoJSON", dstSRS="EPSG:4326",
                                                  layers=["derived_stream_lines"])
    translated = gdal.VectorTranslate(str(streams_wgs84), str(streams_native), options=vector_options)
    if translated is None:
        raise RuntimeError("Could not transform derived stream lines to RFC 7946 WGS84")
    translated = None
    stream_ds = ogr.Open(str(streams_wgs84), 0)
    stream_feature_count = int(stream_ds.GetLayer(0).GetFeatureCount())
    stream_ds = None

    project_path = _create_project(output_dir, candidate_layers, points_path,
                                   reference_path, streams_wgs84, review)
    review["candidates"] = results
    review["drainage_data"] = {
        "authoritative_or_osm_vector_source": None,
        "terrain_derived_network": "GRASS r.watershed over the Copernicus GLO-30-derived projected DEM",
        "network_coverage": "30 m projected DEM context extent; not a mapped or surveyed drainage inventory",
        "vector_feature_count": stream_feature_count,
        "missing_features_uncertainty": (
            "High for urban-scale outlets: no verified storm drains, culverts, channels, road embankments, "
            "or altered urban connections were available. Terrain-derived segments may not follow real infrastructure."
        ),
    }
    review["dem"] = {
        "provider": "Copernicus DEM GLO-30 Public",
        "product_type": "Digital Surface Model (DSM), not bare-earth DTM",
        "source_tile": "Copernicus_DSM_COG_10_N10_00_E076_00_DEM",
        "attribution": "Produced using Copernicus WorldDEM-30 © DLR e.V. 2010–2014 and © Airbus Defence and Space GmbH 2014–2018, provided under COPERNICUS by the European Union and ESA.",
        "source_resolution": "1 arc-second, approximately 30 m",
        "projected_grid_resolution": "30 m",
        "source_crs": "EPSG:4326",
        "processing_crs": "EPSG:32643",
        "vertical_reference": "EGM2008 (EPSG:3855), per Copernicus DEM product documentation",
        "product_acquisition_period": "TanDEM-X 2011–2015; tile-level source mix and local epoch were not independently inspected",
        "published_product_accuracy": {
            "absolute_vertical": "<4 m at 90% linear error (product specification; not a local validation statistic)",
            "relative_vertical": "<2 m for slopes <=20%; <4 m for steeper slopes (90% point-to-point product specification)",
        },
        "data_url": "https://copernicus-dem-30m.s3.amazonaws.com/Copernicus_DSM_COG_10_N10_00_E076_00_DEM/Copernicus_DSM_COG_10_N10_00_E076_00_DEM.tif",
        "limitations": [
            "DSM includes vegetation and buildings; it is not a bare-earth drainage surface.",
            "30 m cells cannot resolve local streets, drains, culverts, small channels, or building-scale flow paths.",
            "No authoritative drainage lines or urban drainage asset inventory was acquired for this review.",
            "Flow routing and filled sinks are model-derived; catchments are provisional and unvalidated.",
        ],
    }
    source_tile = output_dir / "source" / "copernicus_dem_30m" / "Copernicus_DSM_COG_10_N10_00_E076_00_DEM.tif"
    if source_tile.is_file():
        digest = hashlib.sha256()
        with source_tile.open("rb") as source_file:
            for chunk in iter(lambda: source_file.read(1024 * 1024), b""):
                digest.update(chunk)
        review["dem"]["local_cache"] = str(source_tile.relative_to(ROOT))
        review["dem"]["cache_bytes"] = source_tile.stat().st_size
        review["dem"]["sha256"] = digest.hexdigest()

    raw_dem_ds = gdal.Open(str(output_dir / "dem_raw_utm43n_30m.tif"), gdal.GA_ReadOnly)
    conditioned_ds = gdal.Open(str(output_dir / "dem_conditioned_utm43n_30m.tif"), gdal.GA_ReadOnly)
    raw_dem = raw_dem_ds.GetRasterBand(1).ReadAsArray()
    conditioned_dem = conditioned_ds.GetRasterBand(1).ReadAsArray()
    fill_depth = conditioned_dem - raw_dem
    affected = fill_depth > 0.01
    review["processing"]["conditioning_effect"] = {
        "raster_cells_raised_over_0_01m": int(np.count_nonzero(affected)),
        "raster_cells_total": int(affected.size),
        "fraction_raised_over_0_01m": float(np.count_nonzero(affected) / affected.size),
        "maximum_raise_m": float(fill_depth.max()),
        "mean_raise_of_changed_cells_m": float(fill_depth[affected].mean()) if affected.any() else 0.0,
    }
    raw_dem_ds = None
    conditioned_ds = None
    for result in results:
        mask_ds = gdal.Open(str(output_dir / f"candidate_{result['candidate_id']}.tif"), gdal.GA_ReadOnly)
        mask = mask_ds.GetRasterBand(1).ReadAsArray() == 1
        candidate_fill = fill_depth[mask]
        candidate_affected = candidate_fill > 0.01
        result["conditioning_effect"] = {
            "cells_raised_over_0_01m": int(np.count_nonzero(candidate_affected)),
            "fraction_of_catchment_cells_raised": float(np.count_nonzero(candidate_affected) / mask.sum()),
            "maximum_raise_m": float(candidate_fill.max()),
        }
        mask_ds = None
    review["processing"]["conditioning_uncertainty"] = (
        "GRASS depression filling changes material terrain cells inside each provisional candidate; "
        "review the fill-area layer and compare against mapped water/urban drainage before accepting a boundary."
    )
    review["processing"]["flood_solver_invoked"] = False
    review["processing"]["real_geographical_flood_simulation_invoked"] = False
    review["qgis_project"] = project_path.name
    review["supporting_layers"] = [
        "Copernicus DEM source tile and projected terrain context",
        "Raw and hydrologically conditioned DEMs, hillshade, fill areas",
        "D8 drainage direction, flow accumulation, and DEM-derived stream lines",
        "Three outlet-point candidates and three polygonized catchment boundaries",
    ]
    metadata_path = output_dir / "catchment_review_metadata.json"
    metadata_path.write_text(json.dumps(review, indent=2), encoding="utf-8")
    print(f"Candidate review metadata: {metadata_path}")
    for candidate in results:
        print(
            f"{candidate['candidate_id']}: ({candidate['longitude']:.8f}, {candidate['latitude']:.8f}); "
            f"delineated area={candidate['delineated_area_km2']:.4f} km²; "
            f"edge-truncated={candidate['catchment_touches_dem_edge']}; accepted=False"
        )
    return project_path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "outputs" / "chalakudy")
    args = parser.parse_args()
    app = QgsApplication([], False)
    app.initQgis()
    try:
        build(args.output_dir)
    finally:
        app.exitQgis()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
