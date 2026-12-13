# WrySpy

A mobile-friendly web game where players inspect heavily zoomed-in tiles of scanned artwork and guess which scan and tile they are viewing.

## Architecture

- **Frontend:** Native HTML + CSS + JavaScript (`frontend/`) served by Nginx.
- **Backend:** Python FastAPI (`backend/app/`) with Pillow for tile cropping and preview generation.
- **Database:** MySQL 8.0 (`docker/mysql/init.sql`) persisting sessions, targets, timing milestones, and guess timelines.
- **Orchestration:** Docker Compose (`docker-compose.yml`) with `context: .` and per-service Dockerfiles under `docker/<service_name>/Dockerfile`.

## Configuration

1. Copy `.env.example` to `.env` (optional; defaults are provided in `docker-compose.yml`).
2. Place your artwork scan images (`.png`, `.jpg`, `.jpeg`, `.webp`, `.bmp`, `.tif`, `.tiff`) into `./scans/`.

## Running with Docker Compose

```bash
docker compose up --build
```

Then open `http://localhost:8080` in your browser (or `http://<your-lan-ip>:8080` on mobile).

### Game Modes

- **Standard (`/standard.html`):** Random tile from a random scan.
- **Daily (`/daily.html`):** Seeded by the user's local `MM-DD-YYYY` date, resetting at local midnight.
- **Endurance (`/endurance.html`):** Continuous rounds tracking streak, pace, and elapsed time.
- **Dailies (`/dailies.html`):** Deterministic 5-scan sequence seeded by the user's local `MM-DD-YYYY` date.
- **Stats (`/stats.html?session_id=...`):** Session summary, per-round timing milestones, and guess timeline.
