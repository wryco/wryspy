import { apiFetch, formatMs } from "./api.js";

const params = new URLSearchParams(window.location.search);
const sessionId = params.get("session_id");

const els = {
  summaryGrid: document.getElementById("stats-summary"),
  targetsList: document.getElementById("targets-list"),
  timelineList: document.getElementById("timeline-list"),
  playAgainLink: document.getElementById("play-again-link"),
  shareBtn: document.getElementById("share-stats-btn"),
};

function modeToPage(mode) {
  if (mode === "daily") return "/wryspy/daily.html";
  if (mode === "endurance") return "/wryspy/endurance.html";
  if (mode === "dailies") return "/wryspy/dailies.html";
  if (mode === "standard") return "/wryspy/standard.html";
  console.error("Unknown mode: ", mode);
}

async function init() {
  if (!sessionId) {
    els.summaryGrid.innerHTML = `<div class="hud-card"><span class="hud-label">Error</span><span class="hud-value">Missing session_id</span></div>`;
    return;
  }

  try {
    const data = await apiFetch(`/wryspy/api/sessions/${encodeURIComponent(sessionId)}/stats`);
    const s = data.session;
    els.playAgainLink.href = modeToPage(s.mode);

    if (els.shareBtn) {
      els.shareBtn.addEventListener("click", async () => {
        const completed =
          s.total_targets > 0 ? `${s.completed_targets}/${s.total_targets}` : `${s.completed_targets}`;
        const shareText = [
          `WrySpy (${s.mode.toUpperCase()})${s.local_date ? ` — ${s.local_date}` : ""}`,
          `Completed: ${completed} | Time: ${formatMs(s.total_elapsed_ms)} | Accuracy: ${s.accuracy_pct}% (${s.total_guesses} guesses)`,
          window.location.href,
        ].join("\n");

        try {
          if (navigator.share) {
            await navigator.share({ title: "WrySpy Stats", text: shareText, url: window.location.href });
            els.shareBtn.textContent = "Shared!";
          } else if (navigator.clipboard) {
            await navigator.clipboard.writeText(shareText);
            els.shareBtn.textContent = "Copied!";
          }
          setTimeout(() => {
            els.shareBtn.textContent = "Share Stats";
          }, 2000);
        } catch {
          console.error("Failed to share stats");
        }
      });
    }

    const cards = [
      { label: "Mode", value: s.mode.toUpperCase() },
      { label: "Total Time", value: formatMs(s.total_elapsed_ms) },
      { label: "Completed", value: s.total_targets > 0 ? `${s.completed_targets}/${s.total_targets}` : String(s.completed_targets) },
      { label: "Accuracy", value: `${s.accuracy_pct}%` },
      { label: "Total Guesses", value: String(s.total_guesses) },
    ];
    if (s.local_date) {
      cards.push({ label: "Local Date", value: s.local_date });
    }

    els.summaryGrid.innerHTML = cards
      .map(
        (c) => `
        <div class="hud-card">
          <span class="hud-label">${c.label}</span>
          <span class="hud-value">${c.value}</span>
        </div>`
      )
      .join("");

    els.targetsList.innerHTML = data.targets
      .map(
        (t) => `
        <div class="timeline-item">
          <div>
            <strong>Round ${t.target_index + 1}</strong> — ${t.scan_id} (Tile ${t.tile_row + 1},${t.tile_col + 1})
            <div style="color: var(--muted); font-size: 0.8rem;">
              Wrong scans: ${t.wrong_scan_count} · Wrong tiles: ${t.wrong_tile_count}
            </div>
          </div>
          <div style="text-align: right; font-size: 0.82rem;">
            <div>Scan: ${formatMs(t.time_to_scan_ms)}</div>
            <div>Total: ${formatMs(t.time_to_complete_ms)}</div>
          </div>
        </div>`
      )
      .join("");

    els.timelineList.innerHTML = data.timeline
      .map(
        (g) => `
        <div class="timeline-item">
          <div>
            <strong>#${g.target_index + 1}</strong> · ${g.guessed_scan_id} (${g.guessed_row + 1},${g.guessed_col + 1})
          </div>
          <div style="display:flex; align-items:center; gap:0.5rem;">
            <span style="color: var(--muted); font-size: 0.8rem;">${formatMs(g.elapsed_ms)}</span>
            <span class="badge ${g.outcome}">${g.outcome.replace("_", " ")}</span>
          </div>
        </div>`
      )
      .join("");
  } catch (err) {
    els.summaryGrid.innerHTML = `<div class="hud-card"><span class="hud-label">Error</span><span class="hud-value">${err.message}</span></div>`;
  }
}

init();
