"""Export a static PNG preview from the styled Chalakudy QGIS project."""

from __future__ import annotations

import argparse
from pathlib import Path

from qgis.core import (
    Qgis,
    QgsApplication,
    QgsLayoutExporter,
    QgsLayoutItemLabel,
    QgsLayoutItemMap,
    QgsLayoutPoint,
    QgsLayoutSize,
    QgsPrintLayout,
    QgsProject,
    QgsTextFormat,
)
from qgis.PyQt.QtGui import QColor, QFont


ROOT = Path(__file__).resolve().parents[1]


def _set_label_font(label: QgsLayoutItemLabel, font: QFont, color: str = "#182230") -> None:
    text_format = QgsTextFormat()
    text_format.setFont(font)
    text_format.setSize(float(font.pointSize()))
    text_format.setColor(QColor(color))
    label.setTextFormat(text_format)


def export(project_path: Path, image_path: Path) -> Path:
    project_path = project_path.resolve()
    image_path = image_path.resolve()
    project = QgsProject.instance()
    if not project.read(str(project_path)):
        raise RuntimeError(f"Could not open QGIS project: {project_path}")
    if project.crs().authid() != "EPSG:32643":
        raise RuntimeError(f"Preview project CRS mismatch: {project.crs().authid()}")
    invalid = [layer.name() for layer in project.mapLayers().values() if not layer.isValid()]
    if invalid:
        raise RuntimeError(f"Preview project has invalid layers: {invalid}")

    layout = QgsPrintLayout(project)
    layout.initializeDefaults()
    page = layout.pageCollection().pages()[0]
    page.setPageSize(QgsLayoutSize(297, 210, Qgis.LayoutUnit.Millimeters))

    title = QgsLayoutItemLabel(layout)
    title.setText("Chalakudy | terrain-derived catchment candidates")
    title_font = QFont("Segoe UI", 17)
    title_font.setBold(True)
    _set_label_font(title, title_font)
    layout.addLayoutItem(title)
    title.attemptMove(QgsLayoutPoint(14, 8))
    title.attemptResize(QgsLayoutSize(269, 10))

    subtitle = QgsLayoutItemLabel(layout)
    subtitle.setText("Copernicus GLO-30 DSM · 30 m · UTM zone 43N (EPSG:32643)")
    _set_label_font(subtitle, QFont("Segoe UI", 9), "#354154")
    layout.addLayoutItem(subtitle)
    subtitle.attemptMove(QgsLayoutPoint(14, 21))
    subtitle.attemptResize(QgsLayoutSize(269, 7))

    map_item = QgsLayoutItemMap(layout)
    layout.addLayoutItem(map_item)
    map_item.attemptMove(QgsLayoutPoint(14, 31))
    map_item.attemptResize(QgsLayoutSize(269, 151))
    visible_layers = [
        node.layer()
        for node in project.layerTreeRoot().findLayers()
        if node.isVisible() and node.layer().isValid()
    ]
    map_item.setLayers(visible_layers)
    map_item.setKeepLayerSet(True)
    extent = project.viewSettings().defaultViewExtent()
    map_item.zoomToExtent(extent)
    map_item.setFrameEnabled(True)

    legend_note = QgsLayoutItemLabel(layout)
    legend_note.setText(
        "C1 solid red = provisional review candidate (2.211 km²)   ·   "
        "C2 orange / C3 violet dashed = alternatives   ·   "
        "blue lines = DEM-derived flow paths   ·   cross = reference anchor"
    )
    _set_label_font(legend_note, QFont("Segoe UI", 8), "#354154")
    layout.addLayoutItem(legend_note)
    legend_note.attemptMove(QgsLayoutPoint(14, 185))
    legend_note.attemptResize(QgsLayoutSize(269, 7))

    footer = QgsLayoutItemLabel(layout)
    footer.setText(
        "All outlets and boundaries are provisional and unverified against municipal drainage or field data. "
        "No flood simulation was run.  |  Copernicus WorldDEM-30 attribution recorded in project metadata."
    )
    _set_label_font(footer, QFont("Segoe UI", 8), "#354154")
    layout.addLayoutItem(footer)
    footer.attemptMove(QgsLayoutPoint(14, 195))
    footer.attemptResize(QgsLayoutSize(269, 8))

    settings = QgsLayoutExporter.ImageExportSettings()
    settings.dpi = 180
    settings.generateWorldFile = False
    image_path.parent.mkdir(parents=True, exist_ok=True)
    if image_path.exists():
        image_path.unlink()
    result = QgsLayoutExporter(layout).exportToImage(str(image_path), settings)
    if result != QgsLayoutExporter.Success:
        raise RuntimeError(f"QGIS preview export failed with code {result}")
    print(f"Static QGIS preview: {image_path}")
    return image_path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path, default=ROOT / "outputs" / "chalakudy" / "chalakudy_candidate_review.qgz")
    parser.add_argument("--output", type=Path, default=ROOT / "outputs" / "chalakudy" / "chalakudy_candidate_review.png")
    args = parser.parse_args()
    app = QgsApplication([], False)
    app.initQgis()
    try:
        export(args.project, args.output)
    finally:
        app.exitQgis()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
