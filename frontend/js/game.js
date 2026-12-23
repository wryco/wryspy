import { apiFetch, formatMs, getLocalDateKey, getLocalTimezone } from "./api.js";

const mode = document.body.dataset.mode || "standard";

const els = {
  timer: document.getElementById("hud-timer"),
  progress: document.getElementById("hud-progress"),
  guesses: document.getElementById("hud-guesses"),
  tileImg: document.getElementById("target-tile-img"),
  feedback: document.getElementById("feedback-banner"),
  scanPickerSection: document.getElementById("scan-picker-section"),
  scanGrid: document.getElementById("scan-grid"),
  scanSentinel: document.getElementById("scan-sentinel"),
  tilePickerSection: document.getElementById("tile-picker-section"),
  selectedScanTitle: document.getElementById("selected-scan-title"),
  selectedScanImg: document.getElementById("selected-scan-img"),
  tileOverlay: document.getElementById("tile-overlay"),
  submitGuessBtn: document.getElementById("submit-guess-btn"),
  backToScansBtn: document.getElementById("back-to-scans-btn"),
  finishEnduranceBtn: document.getElementById("finish-endurance-btn"),
};

const state = {
  sessionId: null,
  grid: { rows: 4, cols: 4 },
  targetIndex: 0,
  totalTargets: 1,
  completedTargets: 0,
  guessCount: 0,
  roundStartMs: null,
  timerHandle: null,
  scansOffset: 0,
  scansLimit: 200,
  scansHasMore: true,
  scansLoading: false,
  disabledScans: new Set(),
  disabledTiles: new Set(), // key: `${scanId}:${row}:${col}`
  selectedScan: null,
  selectedTile: null,
};

function showFeedback(type, message) {
  els.feedback.className = `feedback show ${type}`;
  els.feedback.textContent = message;
}

function clearFeedback() {
  els.feedback.className = "feedback";
  els.feedback.textContent = "";
}

function updateHud() {
  const elapsed = state.roundStartMs === null ? 0 : Date.now() - state.roundStartMs;
  els.timer.textContent = formatMs(elapsed);
  if (mode === "endurance") {
    els.progress.textContent = `${state.completedTargets} solved`;
  } else if (state.totalTargets > 1) {
    els.progress.textContent = `${Math.min(state.targetIndex + 1, state.totalTargets)} / ${state.totalTargets}`;
  } else {
    els.progress.textContent = "1 / 1";
  }
  els.guesses.textContent = String(state.guessCount);
}

function stopTimer() {
  if (state.timerHandle) {
    clearInterval(state.timerHandle);
    state.timerHandle = null;
  }
}

function startTimer() {
  stopTimer();
  state.timerHandle = setInterval(updateHud, 100);
}

function loadTargetTile(url) {
  return new Promise((resolve, reject) => {
    const cleanup = () => {
      els.tileImg.removeEventListener("load", onLoad);
      els.tileImg.removeEventListener("error", onError);
    };
    const onLoad = () => {
      cleanup();
      resolve();
    };
    const onError = () => {
      cleanup();
      reject(new Error("Failed to load target tile image."));
    };

    els.tileImg.addEventListener("load", onLoad);
    els.tileImg.addEventListener("error", onError);
    els.tileImg.src = url;
  });
}

async function loadMoreScans() {
  if (state.scansLoading || !state.scansHasMore) return;
  state.scansLoading = true;
  els.scanSentinel.textContent = "Loading scans…";

  try {
    const data = await apiFetch(
      `/wryspy/api/scans?limit=${state.scansLimit}&offset=${state.scansOffset}`
    );
    for (const scan of data.items) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "scan-item";
      btn.dataset.scanId = scan.id;
      btn.disabled = state.disabledScans.has(scan.id);
      btn.innerHTML = `
        <img src="${scan.preview_url}" alt="${scan.name}" />
        <!--<div class="scan-name">${scan.name}</div>-->
      `;
      btn.addEventListener("click", () => openTilePicker(scan));
      els.scanGrid.appendChild(btn);
    }

    state.scansOffset += data.items.length;
    state.scansHasMore = data.has_more;
    els.scanSentinel.textContent = data.has_more
      ? "Scroll for more scans…"
      : data.total === 0
        ? "No scans found in scans directory."
        : `All ${data.total} scans loaded`;
  } catch (err) {
    els.scanSentinel.textContent = `Error loading scans: ${err.message}`;
  } finally {
    state.scansLoading = false;
  }
}

function openTilePicker(scan) {
  state.selectedScan = scan;
  state.selectedTile = null;
  els.submitGuessBtn.disabled = true;

  els.selectedScanTitle.textContent = `Select Tile — ${scan.name}`;
  els.selectedScanImg.src = `/wryspy/api/scans/${encodeURIComponent(scan.id)}/preview`;

  els.tileOverlay.innerHTML = "";
  els.tileOverlay.style.gridTemplateColumns = `repeat(${state.grid.cols}, 1fr)`;
  els.tileOverlay.style.gridTemplateRows = `repeat(${state.grid.rows}, 1fr)`;

  for (let r = 0; r < state.grid.rows; r++) {
    for (let c = 0; c < state.grid.cols; c++) {
      const cell = document.createElement("button");
      cell.type = "button";
      cell.className = "tile-cell";
      const key = `${scan.id}:${r}:${c}`;
      cell.disabled = state.disabledTiles.has(key);
      cell.textContent = `${c + 1},${r + 1}`;
      cell.addEventListener("click", () => {
        for (const prev of els.tileOverlay.querySelectorAll(".tile-cell.selected")) {
          prev.classList.remove("selected");
        }
        cell.classList.add("selected");
        state.selectedTile = { row: r, col: c };
        els.submitGuessBtn.disabled = false;
      });
      els.tileOverlay.appendChild(cell);
    }
  }

  els.scanPickerSection.classList.add("hidden");
  els.tilePickerSection.classList.remove("hidden");
}

function backToScanPicker() {
  state.selectedScan = null;
  state.selectedTile = null;
  els.tilePickerSection.classList.add("hidden");
  els.scanPickerSection.classList.remove("hidden");
}

function disableScanButton(scanId) {
  state.disabledScans.add(scanId);
  const btn = els.scanGrid.querySelector(`[data-scan-id="${CSS.escape(scanId)}"]`);
  if (btn) btn.disabled = true;
}

function resetRoundStateForNextTarget() {
  state.disabledScans.clear();
  state.disabledTiles.clear();
  for (const btn of els.scanGrid.querySelectorAll(".scan-item")) {
    btn.disabled = false;
  }
  backToScanPicker();
}

async function handleSubmitGuess() {
  if (!state.selectedScan || !state.selectedTile) return;
  els.submitGuessBtn.disabled = true;
  state.guessCount += 1;
  updateHud();

  try {
    const res = await apiFetch(`/wryspy/api/sessions/${state.sessionId}/guess`, {
      method: "POST",
      body: JSON.stringify({
        scan_id: state.selectedScan.id,
        row: state.selectedTile.row,
        col: state.selectedTile.col,
        client_elapsed_ms: state.roundStartMs === null ? 0 : Date.now() - state.roundStartMs,
      }),
    });

    if (res.outcome === "wrong_scan") {
      disableScanButton(res.disabled_scan_id);
      showFeedback("error", `Wrong scan! "${state.selectedScan.name}" has been eliminated.`);
      backToScanPicker();
      return;
    }

    if (res.outcome === "wrong_tile") {
      const { row, col } = res.disabled_tile;
      state.disabledTiles.add(`${state.selectedScan.id}:${row}:${col}`);
      openTilePicker(state.selectedScan);
      showFeedback(
        "warning",
        `Right scan! Tile (${row + 1}, ${col + 1}) is incorrect — try another tile.`
      );
      return;
    }

    if (res.outcome === "correct") {
      state.completedTargets = res.completed_targets;
      if (res.session_completed) {
        stopTimer();
        window.location.href = res.stats_url;
        return;
      }

      // Advance to next target (Endurance or Dailies)
      state.targetIndex = res.next_target_index;
      resetRoundStateForNextTarget();

      if (mode === "dailies") {
        stopTimer();
        state.roundStartMs = null;
        updateHud();
        await loadTargetTile(res.tile_url);
        state.roundStartMs = Date.now();
        startTimer();
      } else {
        await loadTargetTile(res.tile_url);
      }

      showFeedback("success", "Correct! Next tile loaded.");
      updateHud();
    }
  } catch (err) {
    showFeedback("error", err.message);
    els.submitGuessBtn.disabled = false;
  }
}

async function handleFinishEndurance() {
  if (!state.sessionId) return;
  try {
    const res = await apiFetch(`/wryspy/api/sessions/${state.sessionId}/finish`, {
      method: "POST",
    });
    stopTimer();
    window.location.href = res.stats_url;
  } catch (err) {
    showFeedback("error", err.message);
  }
}

async function init() {
  els.backToScansBtn.addEventListener("click", backToScanPicker);
  els.submitGuessBtn.addEventListener("click", handleSubmitGuess);
  if (els.finishEnduranceBtn) {
    els.finishEnduranceBtn.addEventListener("click", handleFinishEndurance);
  }

  try {
    const session = await apiFetch("/wryspy/api/sessions", {
      method: "POST",
      body: JSON.stringify({
        mode,
        local_date: getLocalDateKey(),
        timezone: getLocalTimezone(),
      }),
    });
    state.sessionId = session.session_id;
    state.grid = session.grid;
    state.totalTargets = session.total_targets;
    state.targetIndex = session.target_index;
    state.roundStartMs = null;

    updateHud();
    loadMoreScans();

    await loadTargetTile(session.tile_url);
    state.roundStartMs = Date.now();
    updateHud();
    startTimer();
  } catch (err) {
    showFeedback("error", `Failed to start game: ${err.message}`);
  }
}

init();
