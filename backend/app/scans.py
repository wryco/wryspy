from io import BytesIO
from pathlib import Path
from PIL import Image
from app.config import GridConfig, SubregionConfig

ALLOWED_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"}


def list_scans(scans_dir: Path) -> list[dict]:
    if not scans_dir.exists() or not scans_dir.is_dir():
        return []
    items: list[dict] = []
    for entry in sorted(scans_dir.iterdir(), key=lambda p: p.name.lower()):
        if entry.is_file() and entry.suffix.lower() in ALLOWED_EXTENSIONS:
            items.append({
                "id": entry.name,
                "name": entry.stem.replace("_", " ").replace("-", " ").title(),
                "filename": entry.name,
            })
    return items


def resolve_scan_path(scans_dir: Path, scan_id: str) -> Path:
    if not scan_id or "/" in scan_id or "\\" in scan_id or ".." in scan_id:
        raise ValueError("Invalid scan_id")
    candidate = (scans_dir / scan_id).resolve()
    if candidate.parent != scans_dir.resolve() or not candidate.is_file():
        raise FileNotFoundError(f"Scan not found: {scan_id}")
    if candidate.suffix.lower() not in ALLOWED_EXTENSIONS:
        raise ValueError("Unsupported file type")
    return candidate


def clamp_subregion(img_w: int, img_h: int, sub: SubregionConfig) -> tuple[int, int, int, int]:
    x0 = max(0, min(sub.x, img_w - 1))
    y0 = max(0, min(sub.y, img_h - 1))
    x1 = max(x0 + 1, min(sub.x + sub.width, img_w))
    y1 = max(y0 + 1, min(sub.y + sub.height, img_h))
    return x0, y0, x1, y1


def render_preview_jpeg(scan_path: Path, sub: SubregionConfig, max_dim: int = 480) -> bytes:
    with Image.open(scan_path) as img:
        x0, y0, x1, y1 = clamp_subregion(img.width, img.height, sub)
        rgb = img.crop((x0, y0, x1, y1)).convert("RGB")
        rgb.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)
        buf = BytesIO()
        rgb.save(buf, format="JPEG", quality=82)
        return buf.getvalue()


def render_tile_png(
    scan_path: Path,
    sub: SubregionConfig,
    grid: GridConfig,
    row: int,
    col: int,
) -> bytes:
    if row < 0 or row >= grid.rows or col < 0 or col >= grid.cols:
        raise ValueError("Tile coordinates out of bounds")

    with Image.open(scan_path) as img:
        rgb = img.convert("RGB")
        x0, y0, x1, y1 = clamp_subregion(rgb.width, rgb.height, sub)
        sub_w = x1 - x0
        sub_h = y1 - y0

        tile_w = sub_w / grid.cols
        tile_h = sub_h / grid.rows

        left = int(round(x0 + col * tile_w))
        top = int(round(y0 + row * tile_h))
        right = max(left + 1, min(int(round(x0 + (col + 1) * tile_w)), rgb.width))
        bottom = max(top + 1, min(int(round(y0 + (row + 1) * tile_h)), rgb.height))

        crop = rgb.crop((left, top, right, bottom))
        buf = BytesIO()
        crop.save(buf, format="PNG")
        return buf.getvalue()
