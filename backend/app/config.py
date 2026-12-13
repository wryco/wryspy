import json
import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class SubregionConfig:
    x: int
    y: int
    width: int
    height: int


@dataclass(frozen=True)
class GridConfig:
    rows: int
    cols: int


@dataclass(frozen=True)
class AppConfig:
    scans_dir: Path
    subregion: SubregionConfig
    grid: GridConfig
    dailies_count: int
    mysql_host: str
    mysql_port: int
    mysql_database: str
    mysql_user: str
    mysql_password: str


def load_config() -> AppConfig:
    config_file = Path(os.getenv("CONFIG_FILE", "/app/config.json"))
    file_data: dict = {}
    if config_file.is_file():
        with config_file.open("r", encoding="utf-8") as f:
            file_data = json.load(f)

    sub_data = file_data.get("subregion", {})
    grid_data = file_data.get("grid", {})

    subregion = SubregionConfig(
        x=int(os.getenv("SUBREGION_X", sub_data.get("x", 0))),
        y=int(os.getenv("SUBREGION_Y", sub_data.get("y", 0))),
        width=int(os.getenv("SUBREGION_WIDTH", sub_data.get("width", 1000))),
        height=int(os.getenv("SUBREGION_HEIGHT", sub_data.get("height", 1000))),
    )

    grid = GridConfig(
        rows=max(1, int(os.getenv("GRID_ROWS", grid_data.get("rows", 4)))),
        cols=max(1, int(os.getenv("GRID_COLS", grid_data.get("cols", 4)))),
    )

    return AppConfig(
        scans_dir=Path(os.getenv("SCANS_DIR", "/app/scans")).resolve(),
        subregion=subregion,
        grid=grid,
        dailies_count=max(1, int(os.getenv("DAILIES_COUNT", file_data.get("dailies_count", 5)))),
        mysql_host=os.getenv("MYSQL_HOST", "mysql"),
        mysql_port=int(os.getenv("MYSQL_PORT", "3306")),
        mysql_database=os.getenv("MYSQL_DATABASE", "wryspy"),
        mysql_user=os.getenv("MYSQL_USER", "wryspy"),
        mysql_password=os.getenv("MYSQL_PASSWORD", "wryspy_secret"),
    )
