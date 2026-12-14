import hashlib
import random
import time
import uuid
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Query, Response
from fastapi.middleware.cors import CORSMiddleware

from app.config import AppConfig, load_config
from app.db import get_db, init_db_pool
from app.models import CreateSessionRequest, GuessRequest
from app.scans import (
    list_scans,
    render_preview_jpeg,
    render_tile_png,
    resolve_scan_path,
)

cfg: AppConfig = load_config()


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db_pool(cfg)
    yield


app = FastAPI(title="WrySpy API", version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


def now_ms() -> int:
    return int(time.time() * 1000)


def seeded_rng(mode: str, local_date: str | None) -> random.Random:
    date_key = local_date or time.strftime("%m-%d-%Y")
    seed_str = f"wryspy:{mode}:{date_key}"
    digest = hashlib.sha256(seed_str.encode("utf-8")).hexdigest()
    return random.Random(int(digest, 16))


def pick_targets(
    scans: list[dict],
    mode: str,
    local_date: str | None,
    count: int,
) -> list[tuple[str, int, int]]:
    if not scans:
        raise HTTPException(status_code=503, detail="No scans available in scans directory")

    rng = seeded_rng(mode, local_date) if mode in ("daily", "dailies") else random.Random()
    targets: list[tuple[str, int, int]] = []
    used_scans: set[str] = set()

    for _ in range(count):
        pool = [s for s in scans if s["id"] not in used_scans]
        if not pool:
            pool = scans
        chosen = rng.choice(pool)
        used_scans.add(chosen["id"])
        row = rng.randrange(0, cfg.grid.rows)
        col = rng.randrange(0, cfg.grid.cols)
        targets.append((chosen["id"], row, col))

    return targets


@app.get("/wryspy/api/health")
def health():
    return {"status": "ok"}


@app.get("/wryspy/api/config")
def get_config():
    scans = list_scans(cfg.scans_dir)
    return {
        "subregion": {
            "x": cfg.subregion.x,
            "y": cfg.subregion.y,
            "width": cfg.subregion.width,
            "height": cfg.subregion.height,
        },
        "grid": {
            "rows": cfg.grid.rows,
            "cols": cfg.grid.cols,
            "total_tiles": cfg.grid.rows * cfg.grid.cols,
        },
        "dailies_count": cfg.dailies_count,
        "total_scans": len(scans),
    }


@app.get("/wryspy/api/scans")
def get_scans(
    limit: int = Query(default=20, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
):
    scans = list_scans(cfg.scans_dir)
    total = len(scans)
    page = scans[offset : offset + limit]
    items = [
        {
            "id": s["id"],
            "name": s["name"],
            "preview_url": f"/wryspy/api/scans/{s['id']}/preview",
        }
        for s in page
    ]
    return {
        "items": items,
        "total": total,
        "limit": limit,
        "offset": offset,
        "has_more": offset + limit < total,
    }


@app.get("/wryspy/api/scans/{scan_id}/preview")
def get_scan_preview(scan_id: str, max_dim: int = Query(default=480, ge=64, le=1600)):
    try:
        path = resolve_scan_path(cfg.scans_dir, scan_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid scan_id")
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Scan not found")

    data = render_preview_jpeg(path, max_dim=max_dim, sub=cfg.subregion)
    return Response(
        content=data,
        media_type="image/jpeg",
        headers={"Cache-Control": "public, max-age=86400"},
    )


@app.post("/wryspy/api/sessions")
def create_session(req: CreateSessionRequest):
    scans = list_scans(cfg.scans_dir)
    if not scans:
        raise HTTPException(status_code=503, detail="No scans available")

    session_id = uuid.uuid4().hex
    started = now_ms()

    if req.mode == "dailies":
        total_targets = cfg.dailies_count
    elif req.mode == "endurance":
        total_targets = 0  # open-ended
    else:
        total_targets = 1

    initial_count = total_targets if total_targets > 0 else 1
    targets = pick_targets(scans, req.mode, req.local_date, initial_count)

    with get_db() as conn:
        cur = conn.cursor()
        cur.execute(
            """
            INSERT INTO sessions (id, mode, local_date, timezone, total_targets, completed_targets, status, started_at)
            VALUES (%s, %s, %s, %s, %s, 0, 'active', %s)
            """,
            (session_id, req.mode, req.local_date, req.timezone, total_targets, started),
        )
        for idx, (scan_id, row, col) in enumerate(targets):
            t_start = started if idx == 0 else None
            cur.execute(
                """
                INSERT INTO session_targets (session_id, target_index, scan_id, tile_row, tile_col, started_at)
                VALUES (%s, %s, %s, %s, %s, %s)
                """,
                (session_id, idx, scan_id, row, col, t_start),
            )
        cur.close()

    return {
        "session_id": session_id,
        "mode": req.mode,
        "local_date": req.local_date,
        "timezone": req.timezone,
        "target_index": 0,
        "total_targets": total_targets,
        "completed_targets": 0,
        "started_at": started,
        "tile_url": f"/wryspy/api/sessions/{session_id}/tile?target=0&t={started}",
        "grid": {"rows": cfg.grid.rows, "cols": cfg.grid.cols},
        "subregion": {
            "x": cfg.subregion.x,
            "y": cfg.subregion.y,
            "width": cfg.subregion.width,
            "height": cfg.subregion.height,
        },
    }


@app.get("/wryspy/api/sessions/{session_id}/tile")
def get_session_tile(session_id: str, target: int = Query(default=0, ge=0)):
    with get_db() as conn:
        cur = conn.cursor(dictionary=True)
        cur.execute(
            """
            SELECT scan_id, tile_row, tile_col
            FROM session_targets
            WHERE session_id = %s AND target_index = %s
            """,
            (session_id, target),
        )
        row = cur.fetchone()
        cur.close()

    if not row:
        raise HTTPException(status_code=404, detail="Target not found")

    try:
        path = resolve_scan_path(cfg.scans_dir, row["scan_id"])
        png_bytes = render_tile_png(
            path, cfg.subregion, cfg.grid, row["tile_row"], row["tile_col"]
        )
    except (ValueError, FileNotFoundError) as exc:
        raise HTTPException(status_code=404, detail=str(exc))

    return Response(
        content=png_bytes,
        media_type="image/png",
        headers={"Cache-Control": "no-store"},
    )


@app.post("/wryspy/api/sessions/{session_id}/guess")
def submit_guess(session_id: str, req: GuessRequest):
    if req.row < 0 or req.row >= cfg.grid.rows or req.col < 0 or req.col >= cfg.grid.cols:
        raise HTTPException(status_code=400, detail="Tile coordinates out of bounds")

    try:
        resolve_scan_path(cfg.scans_dir, req.scan_id)
    except (ValueError, FileNotFoundError):
        raise HTTPException(status_code=400, detail="Invalid scan_id")

    ts = now_ms()

    with get_db() as conn:
        cur = conn.cursor(dictionary=True)
        cur.execute("SELECT * FROM sessions WHERE id = %s", (session_id,))
        session = cur.fetchone()
        if not session:
            cur.close()
            raise HTTPException(status_code=404, detail="Session not found")
        if session["status"] != "active":
            cur.close()
            raise HTTPException(status_code=400, detail="Session is already completed")

        cur.execute(
            """
            SELECT * FROM session_targets
            WHERE session_id = %s AND completed_at IS NULL
            ORDER BY target_index ASC
            LIMIT 1
            """,
            (session_id,),
        )
        target = cur.fetchone()
        if not target:
            cur.close()
            raise HTTPException(status_code=400, detail="No active target")

        target_index = target["target_index"]
        t_started = target["started_at"] or session["started_at"]
        elapsed_ms = max(0, ts - t_started)

        if req.scan_id != target["scan_id"]:
            outcome = "wrong_scan"
            cur.execute(
                """
                UPDATE session_targets
                SET wrong_scan_count = wrong_scan_count + 1
                WHERE id = %s
                """,
                (target["id"],),
            )
            cur.execute(
                """
                INSERT INTO guesses (session_id, target_index, guessed_scan_id, guessed_row, guessed_col, outcome, elapsed_ms)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                """,
                (session_id, target_index, req.scan_id, req.row, req.col, outcome, elapsed_ms),
            )
            cur.close()
            return {
                "outcome": outcome,
                "disabled_scan_id": req.scan_id,
                "target_index": target_index,
                "elapsed_ms": elapsed_ms,
            }

        # Right scan!
        scan_found_at = target["scan_found_at"] or ts

        if req.row != target["tile_row"] or req.col != target["tile_col"]:
            outcome = "wrong_tile"
            cur.execute(
                """
                UPDATE session_targets
                SET scan_found_at = COALESCE(scan_found_at, %s),
                    wrong_tile_count = wrong_tile_count + 1
                WHERE id = %s
                """,
                (scan_found_at, target["id"]),
            )
            cur.execute(
                """
                INSERT INTO guesses (session_id, target_index, guessed_scan_id, guessed_row, guessed_col, outcome, elapsed_ms)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                """,
                (session_id, target_index, req.scan_id, req.row, req.col, outcome, elapsed_ms),
            )
            cur.close()
            return {
                "outcome": outcome,
                "scan_id": req.scan_id,
                "disabled_tile": {"row": req.row, "col": req.col},
                "target_index": target_index,
                "elapsed_ms": elapsed_ms,
            }

        # Correct scan AND correct tile!
        outcome = "correct"
        cur.execute(
            """
            UPDATE session_targets
            SET scan_found_at = COALESCE(scan_found_at, %s),
                completed_at = %s
            WHERE id = %s
            """,
            (scan_found_at, ts, target["id"]),
        )
        cur.execute(
            """
            INSERT INTO guesses (session_id, target_index, guessed_scan_id, guessed_row, guessed_col, outcome, elapsed_ms)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            """,
            (session_id, target_index, req.scan_id, req.row, req.col, outcome, elapsed_ms),
        )

        new_completed = session["completed_targets"] + 1
        next_index = target_index + 1

        if session["mode"] == "endurance":
            scans = list_scans(cfg.scans_dir)
            next_scan, next_row, next_col = pick_targets(scans, "endurance", None, 1)[0]
            cur.execute(
                """
                INSERT INTO session_targets (session_id, target_index, scan_id, tile_row, tile_col, started_at)
                VALUES (%s, %s, %s, %s, %s, %s)
                """,
                (session_id, next_index, next_scan, next_row, next_col, ts),
            )
            cur.execute(
                "UPDATE sessions SET completed_targets = %s WHERE id = %s",
                (new_completed, session_id),
            )
            cur.close()
            return {
                "outcome": outcome,
                "session_completed": False,
                "completed_targets": new_completed,
                "total_targets": 0,
                "next_target_index": next_index,
                "tile_url": f"/wryspy/api/sessions/{session_id}/tile?target={next_index}&t={ts}",
                "elapsed_ms": elapsed_ms,
            }

        if next_index < session["total_targets"]:
            cur.execute(
                """
                UPDATE session_targets
                SET started_at = %s
                WHERE session_id = %s AND target_index = %s
                """,
                (ts, session_id, next_index),
            )
            cur.execute(
                "UPDATE sessions SET completed_targets = %s WHERE id = %s",
                (new_completed, session_id),
            )
            cur.close()
            return {
                "outcome": outcome,
                "session_completed": False,
                "completed_targets": new_completed,
                "total_targets": session["total_targets"],
                "next_target_index": next_index,
                "tile_url": f"/wryspy/api/sessions/{session_id}/tile?target={next_index}&t={ts}",
                "elapsed_ms": elapsed_ms,
            }

        # Session finished
        cur.execute(
            """
            UPDATE sessions
            SET completed_targets = %s, status = 'completed', completed_at = %s
            WHERE id = %s
            """,
            (new_completed, ts, session_id),
        )
        cur.close()
        return {
            "outcome": outcome,
            "session_completed": True,
            "completed_targets": new_completed,
            "total_targets": session["total_targets"],
            "stats_url": f"/wryspy/stats?session_id={session_id}",
            "elapsed_ms": elapsed_ms,
        }


@app.post("/wryspy/api/sessions/{session_id}/finish")
def finish_session(session_id: str):
    ts = now_ms()
    with get_db() as conn:
        cur = conn.cursor(dictionary=True)
        cur.execute("SELECT * FROM sessions WHERE id = %s", (session_id,))
        session = cur.fetchone()
        if not session:
            cur.close()
            raise HTTPException(status_code=404, detail="Session not found")

        cur.execute(
            """
            UPDATE sessions
            SET status = 'completed', completed_at = COALESCE(completed_at, %s)
            WHERE id = %s
            """,
            (ts, session_id),
        )
        cur.close()

    return {
        "session_id": session_id,
        "status": "completed",
        "stats_url": f"/wryspy/stats?session_id={session_id}",
    }


@app.get("/wryspy/api/sessions/{session_id}/stats")
def get_session_stats(session_id: str):
    with get_db() as conn:
        cur = conn.cursor(dictionary=True)
        cur.execute("SELECT * FROM sessions WHERE id = %s", (session_id,))
        session = cur.fetchone()
        if not session:
            cur.close()
            raise HTTPException(status_code=404, detail="Session not found")

        cur.execute(
            """
            SELECT * FROM session_targets
            WHERE session_id = %s
            ORDER BY target_index ASC
            """,
            (session_id,),
        )
        targets = cur.fetchall()

        cur.execute(
            """
            SELECT * FROM guesses
            WHERE session_id = %s
            ORDER BY id ASC
            """,
            (session_id,),
        )
        guesses = cur.fetchall()
        cur.close()

    total_guesses = len(guesses)
    correct_guesses = sum(1 for g in guesses if g["outcome"] == "correct")
    accuracy = round((correct_guesses / total_guesses) * 100, 1) if total_guesses > 0 else 0.0

    session_end = session["completed_at"] or now_ms()
    total_elapsed_ms = max(0, session_end - session["started_at"])

    target_summaries = []
    for t in targets:
        t_start = t["started_at"] or session["started_at"]
        time_to_scan_ms = (
            max(0, t["scan_found_at"] - t_start) if t["scan_found_at"] else None
        )
        time_to_complete_ms = (
            max(0, t["completed_at"] - t_start) if t["completed_at"] else None
        )
        target_summaries.append(
            {
                "target_index": t["target_index"],
                "scan_id": t["scan_id"],
                "tile_row": t["tile_row"],
                "tile_col": t["tile_col"],
                "wrong_scan_count": t["wrong_scan_count"],
                "wrong_tile_count": t["wrong_tile_count"],
                "time_to_scan_ms": time_to_scan_ms,
                "time_to_complete_ms": time_to_complete_ms,
                "completed": t["completed_at"] is not None,
            }
        )

    return {
        "session": {
            "id": session["id"],
            "mode": session["mode"],
            "local_date": session["local_date"],
            "timezone": session["timezone"],
            "status": session["status"],
            "total_targets": session["total_targets"],
            "completed_targets": session["completed_targets"],
            "total_elapsed_ms": total_elapsed_ms,
            "total_guesses": total_guesses,
            "accuracy_pct": accuracy,
        },
        "targets": target_summaries,
        "timeline": [
            {
                "id": g["id"],
                "target_index": g["target_index"],
                "guessed_scan_id": g["guessed_scan_id"],
                "guessed_row": g["guessed_row"],
                "guessed_col": g["guessed_col"],
                "outcome": g["outcome"],
                "elapsed_ms": g["elapsed_ms"],
            }
            for g in guesses
        ],
    }
