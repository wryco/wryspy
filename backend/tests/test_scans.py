from pathlib import Path
from PIL import Image
import pytest

from app.config import GridConfig, SubregionConfig
from app.scans import clamp_subregion, list_scans, render_tile_png, resolve_scan_path


def test_path_traversal_blocked(tmp_path: Path):
    scans_dir = tmp_path / "scans"
    scans_dir.mkdir()
    (tmp_path / "secret.png").write_bytes(b"secret")

    with pytest.raises(ValueError):
        resolve_scan_path(scans_dir, "../secret.png")

    with pytest.raises(ValueError):
        resolve_scan_path(scans_dir, "a/b.png")

    with pytest.raises(FileNotFoundError):
        resolve_scan_path(scans_dir, "missing.png")


def test_clamp_subregion():
    x0, y0, x1, y1 = clamp_subregion(1200, 1200, SubregionConfig(100, 100, 1000, 1000))
    assert (x0, y0, x1, y1) == (100, 100, 1100, 1100)

    x0, y0, x1, y1 = clamp_subregion(500, 500, SubregionConfig(100, 100, 1000, 1000))
    assert (x0, y0, x1, y1) == (100, 100, 500, 500)


def test_render_tile_png(tmp_path: Path):
    img_path = tmp_path / "art.png"
    img = Image.new("RGB", (1200, 1200), color=(20, 40, 60))
    img.save(img_path)

    sub = SubregionConfig(100, 100, 1000, 1000)
    grid = GridConfig(4, 4)

    tile_bytes = render_tile_png(img_path, sub, grid, row=1, col=2)
    assert len(tile_bytes) > 0

    with pytest.raises(ValueError):
        render_tile_png(img_path, sub, grid, row=4, col=0)


def test_list_scans(tmp_path: Path):
    (tmp_path / "starry_night.png").write_bytes(b"x")
    (tmp_path / "notes.txt").write_text("ignore")
    scans = list_scans(tmp_path)
    assert len(scans) == 1
    assert scans[0]["id"] == "starry_night.png"
    assert scans[0]["name"] == "Starry Night"
