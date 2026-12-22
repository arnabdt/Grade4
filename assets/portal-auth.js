/**
 * Grade 4 Practice Portal — Shared Authentication Gate & Score Recorder
 * Loaded by root index.html and every exam HTML file in NJSLA/, perennialmath/, and continental-mathematics/.
 */
(function () {
  "use strict";

  const STORAGE_SESSION_KEY = "g4_portal_session_v1";
  const STORAGE_URL_KEY = "g4_portal_script_url_v1";
  const STORAGE_QUEUE_KEY = "g4_portal_pending_attempts_v1";
  const STORAGE_LOCAL_CACHE_KEY = "g4_portal_cached_attempts_v1";

  const isHubPage = Boolean(window.G4_IS_HUB);

  function getRootPrefix() {
    if (isHubPage) return "./";
    const path = window.location.pathname;
    if (/\/(NJSLA|perennialmath|continental-mathematics)\/[^/]+\/[^/]+$/i.test(path)) {
      return "../../";
    }
    return "./";
  }

  function getExamRelPath() {
    const path = window.location.pathname.replace(/\\/g, "/");
    const m = path.match(/((?:NJSLA|perennialmath|continental-mathematics)\/[^/]+\/[^/]+\.html)$/i);
    if (m) return m[1];
    return path.split("/").slice(-3).join("/");
  }

  function detectTrack(relPath, title) {
    const p = (relPath || "").toLowerCase();
    const t = (title || "").toLowerCase();
    if (p.startsWith("njsla/")) {
      if (p.includes("ela") || t.includes("ela")) return "NJSLA ELA";
      return "NJSLA Math";
    }
    if (p.startsWith("perennialmath/")) return "Perennial Math";
    if (p.startsWith("continental-mathematics/")) return "Continental Math";
    return "Grade 4 Practice";
  }

  function detectExamDate(relPath) {
    const m = (relPath || "").match(/\/(\d{4}-\d{2}-\d{2})\//);
    return m ? m[1] : new Date().toISOString().slice(0, 10);
  }

  function getAppsScriptUrl() {
    const cfg = window.G4_PORTAL_CONFIG || {};
    const fromCfg = String(cfg.APPS_SCRIPT_URL || "").trim();
    if (fromCfg) return fromCfg;
    return String(localStorage.getItem(STORAGE_URL_KEY) || "").trim();
  }

  function setAppsScriptUrl(url) {
    const clean = String(url || "").trim();
    if (clean) localStorage.setItem(STORAGE_URL_KEY, clean);
    else localStorage.removeItem(STORAGE_URL_KEY);
  }

  function getStoredSession() {
    try {
      const raw = localStorage.getItem(STORAGE_SESSION_KEY);
      if (!raw) return null;
      const parsed = JSON.parse(raw);
      if (!parsed || !parsed.token || !parsed.user || !parsed.user.username) return null;
      return parsed;
    } catch (e) {
      return null;
    }
  }

  function saveSession(token, user, sheetUrl) {
    const obj = {
      token: token,
      user: user,
      sheetUrl: sheetUrl || (window.G4_PORTAL_CONFIG && window.G4_PORTAL_CONFIG.SHEET_URL) || "",
      savedAt: Date.now()
    };
    localStorage.setItem(STORAGE_SESSION_KEY, JSON.stringify(obj));
    return obj;
  }

  function clearSession() {
    localStorage.removeItem(STORAGE_SESSION_KEY);
  }

  function getLocalCachedAttempts() {
    try {
      return JSON.parse(localStorage.getItem(STORAGE_LOCAL_CACHE_KEY) || "[]");
    } catch (e) {
      return [];
    }
  }

  function addLocalCachedAttempt(attempt) {
    try {
      const list = getLocalCachedAttempts().filter(a => a.attemptId !== attempt.attemptId);
      list.unshift(attempt);
      localStorage.setItem(STORAGE_LOCAL_CACHE_KEY, JSON.stringify(list.slice(0, 200)));
    } catch (e) { /* ignore quota errors */ }
  }

  function getPendingQueue() {
    try {
      return JSON.parse(localStorage.getItem(STORAGE_QUEUE_KEY) || "[]");
    } catch (e) {
      return [];
    }
  }

  function setPendingQueue(list) {
    try {
      localStorage.setItem(STORAGE_QUEUE_KEY, JSON.stringify(list));
    } catch (e) { /* ignore */ }
  }

  async function callApi(payload) {
    const url = getAppsScriptUrl();
    if (!url) {
      throw new Error("Google Sheet Web App URL is not configured yet.");
    }
    const res = await fetch(url, {
      method: "POST",
      headers: { "Content-Type": "text/plain;charset=utf-8" },
      body: JSON.stringify(payload)
    });
    const text = await res.text();
    let data;
    try {
      data = JSON.parse(text);
    } catch (err) {
      throw new Error("Unexpected response from Apps Script Web App. Check that Who has access is set to 'Anyone'.");
    }
    return data;
  }

  async function flushPendingAttempts() {
    const session = getStoredSession();
    const url = getAppsScriptUrl();
    if (!session || !url) return;
    const queue = getPendingQueue();
    if (!queue.length) return;

    const remaining = [];
    for (let i = 0; i < queue.length; i++) {
      const item = queue[i];
      try {
        const resp = await callApi({
          action: "submitAttempt",
          token: session.token,
          attempt: item
        });
        if (!resp || !resp.ok) {
          remaining.push(item);
        }
      } catch (e) {
        remaining.push(item);
      }
    }
    setPendingQueue(remaining);
  }

  function htmlToReadableText(htmlStr) {
    if (htmlStr === null || htmlStr === undefined) return "";
    const div = document.createElement("div");
    div.innerHTML = String(htmlStr);
    // Convert .mixed and .frac spans into readable "4 3/5" and "3/4"
    div.querySelectorAll(".frac").forEach(f => {
      const n = f.querySelector(".num");
      const d = f.querySelector(".den");
      if (n && d) {
        f.replaceWith(` ${n.textContent.trim()}/${d.textContent.trim()} `);
      }
    });
    return div.textContent.replace(/\s+/g, " ").trim();
  }

  function formatSeconds(sec) {
    const s = Math.max(0, Math.floor(Number(sec) || 0));
    const m = String(Math.floor(s / 60)).padStart(2, "0");
    const r = String(s % 60).padStart(2, "0");
    return `${m}:${r}`;
  }

  function injectStyles() {
    if (document.getElementById("g4-portal-auth-styles")) return;
    const style = document.createElement("style");
    style.id = "g4-portal-auth-styles";
    style.textContent = `
      #g4AuthOverlay {
        position: fixed;
        inset: 0;
        z-index: 99999;
        background: linear-gradient(135deg, #1e1b4b 0%, #312e81 55%, #0f766e 100%);
        display: flex;
        align-items: center;
        justify-content: center;
        padding: 20px;
        font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
      }
      #g4AuthOverlay.hidden { display: none !important; }
      .g4-auth-card {
        background: #ffffff;
        color: #0f172a;
        width: 100%;
        max-width: 430px;
        border-radius: 18px;
        padding: 28px 26px;
        box-shadow: 0 24px 60px rgba(15, 23, 42, 0.42);
      }
      .g4-auth-badge {
        display: inline-block;
        background: #eef2ff;
        color: #4338ca;
        font-weight: 800;
        font-size: 11.5px;
        letter-spacing: 0.06em;
        text-transform: uppercase;
        padding: 5px 11px;
        border-radius: 999px;
        margin-bottom: 10px;
      }
      .g4-auth-card h2 {
        margin: 0 0 6px;
        font-size: 22px;
        font-weight: 800;
        color: #0f172a;
      }
      .g4-auth-sub {
        margin: 0 0 18px;
        font-size: 14px;
        color: #5b6b82;
        line-height: 1.45;
      }
      .g4-field { margin-bottom: 14px; }
      .g4-field label {
        display: block;
        font-size: 12.5px;
        font-weight: 700;
        color: #334155;
        margin-bottom: 5px;
      }
      .g4-field input {
        width: 100%;
        padding: 11px 13px;
        border: 1.5px solid #cbd5e1;
        border-radius: 10px;
        font-size: 15px;
        color: #0f172a;
        background: #f8fafc;
        box-sizing: border-box;
      }
      .g4-field input:focus {
        outline: none;
        border-color: #4338ca;
        background: #ffffff;
        box-shadow: 0 0 0 3px rgba(67, 56, 202, 0.14);
      }
      .g4-auth-btn {
        width: 100%;
        border: none;
        border-radius: 11px;
        padding: 12px 16px;
        font-size: 15px;
        font-weight: 800;
        background: #4338ca;
        color: #ffffff;
        cursor: pointer;
        transition: background 0.15s ease;
      }
      .g4-auth-btn:hover:not(:disabled) { background: #3730a3; }
      .g4-auth-btn:disabled { opacity: 0.6; cursor: wait; }
      .g4-auth-err {
        background: #fef2f2;
        border: 1px solid #fecaca;
        color: #b91c1c;
        padding: 10px 12px;
        border-radius: 10px;
        font-size: 13px;
        font-weight: 600;
        margin-bottom: 14px;
        display: none;
      }
      .g4-setup-box {
        background: #fffbeb;
        border: 1px solid #fcd34d;
        border-radius: 12px;
        padding: 12px 13px;
        margin-bottom: 15px;
        font-size: 12.5px;
        color: #78350f;
      }
      .g4-setup-box a { color: #4338ca; font-weight: 700; }
      .g4-user-bar {
        display: inline-flex;
        align-items: center;
        gap: 8px;
        flex-wrap: wrap;
      }
      .g4-user-chip {
        background: rgba(255, 255, 255, 0.16);
        color: #ffffff;
        padding: 5px 11px;
        border-radius: 999px;
        font-size: 12.5px;
        font-weight: 700;
        text-decoration: none;
        border: 1px solid rgba(255, 255, 255, 0.2);
      }
      .g4-user-chip:hover { background: rgba(255, 255, 255, 0.25); }
      button.g4-user-chip { cursor: pointer; font-family: inherit; }
      .g4-admin-banner {
        max-width: 1080px;
        margin: 14px auto 0;
        padding: 0 18px;
      }
      .g4-admin-banner-inner {
        background: #fffbeb;
        border: 1px solid #fcd34d;
        color: #92400e;
        padding: 10px 16px;
        border-radius: 12px;
        font-size: 13.5px;
        font-weight: 600;
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        justify-content: space-between;
        gap: 10px;
      }
      .g4-save-status {
        display: inline-flex;
        align-items: center;
        gap: 6px;
        margin-top: 10px;
        padding: 6px 13px;
        border-radius: 999px;
        font-size: 12.5px;
        font-weight: 700;
        background: rgba(255, 255, 255, 0.2);
        color: #ffffff;
      }
      @media print {
        #g4AuthOverlay, .g4-admin-banner, .g4-user-bar { display: none !important; }
      }
    `;
    document.head.appendChild(style);
  }

  function buildAuthOverlay() {
    let overlay = document.getElementById("g4AuthOverlay");
    if (overlay) return overlay;

    const cfg = window.G4_PORTAL_CONFIG || {};
    const hasConfiguredUrl = Boolean(String(cfg.APPS_SCRIPT_URL || "").trim());
    const savedUrl = getAppsScriptUrl();

    overlay = document.createElement("div");
    overlay.id = "g4AuthOverlay";
    overlay.innerHTML = `
      <div class="g4-auth-card" role="dialog" aria-modal="true" aria-labelledby="g4AuthTitle">
        <span class="g4-auth-badge">Protected Practice Portal</span>
        <h2 id="g4AuthTitle">Sign In to Continue</h2>
        <p class="g4-auth-sub">Enter your Student or Admin username and password from your Grade 4 Google Sheet.</p>

        <div class="g4-auth-err" id="g4AuthErr"></div>

        <form id="g4AuthForm" autocomplete="on">
          <div class="g4-setup-box" id="g4SetupBox" style="display:${savedUrl ? "none" : "block"};">
            <div style="font-weight:800; margin-bottom:4px;">One-Time Web App Connection</div>
            <div style="margin-bottom:8px;">
              Paste the Google Apps Script Web App URL (ending in <code>/exec</code>) deployed from your
              <a href="${cfg.SHEET_URL || "#"}" target="_blank" rel="noopener">Grade 4 Google Sheet</a>:
            </div>
            <input type="url" id="g4ScriptUrlInput" placeholder="https://script.google.com/macros/s/.../exec" value="${savedUrl.replace(/"/g, "&quot;")}" style="width:100%; padding:8px 10px; border-radius:8px; border:1px solid #f59e0b; font-size:12.5px; background:#fff;" />
          </div>

          <div class="g4-field">
            <label for="g4UsernameInput">Username</label>
            <input type="text" id="g4UsernameInput" name="username" autocomplete="username" placeholder="e.g. Aahan or admin" required />
          </div>

          <div class="g4-field">
            <label for="g4PasswordInput">Password</label>
            <input type="password" id="g4PasswordInput" name="password" autocomplete="current-password" placeholder="Enter password" required />
          </div>

          <button type="submit" class="g4-auth-btn" id="g4SignInBtn">Sign In &rarr;</button>
        </form>

        ${!hasConfiguredUrl && savedUrl ? `
          <div style="margin-top:12px; text-align:center;">
            <button type="button" id="g4EditUrlBtn" style="background:none; border:none; color:#64748b; font-size:12px; cursor:pointer; text-decoration:underline;">
              Change Apps Script Web App URL
            </button>
          </div>
        ` : ""}
      </div>
    `;

    document.body.prepend(overlay);

    const editBtn = overlay.querySelector("#g4EditUrlBtn");
    if (editBtn) {
      editBtn.addEventListener("click", () => {
        const box = overlay.querySelector("#g4SetupBox");
        if (box) box.style.display = box.style.display === "none" ? "block" : "none";
      });
    }

    const form = overlay.querySelector("#g4AuthForm");
    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const errEl = overlay.querySelector("#g4AuthErr");
      const btn = overlay.querySelector("#g4SignInBtn");
      const urlInput = overlay.querySelector("#g4ScriptUrlInput");
      const username = overlay.querySelector("#g4UsernameInput").value.trim();
      const password = overlay.querySelector("#g4PasswordInput").value;

      errEl.style.display = "none";

      if (urlInput && urlInput.offsetParent !== null) {
        const candidateUrl = urlInput.value.trim();
        if (!candidateUrl || !candidateUrl.startsWith("https://script.google.com/")) {
          errEl.textContent = "Please paste a valid Google Apps Script Web App URL starting with https://script.google.com/...";
          errEl.style.display = "block";
          return;
        }
        setAppsScriptUrl(candidateUrl);
      }

      if (!getAppsScriptUrl()) {
        const box = overlay.querySelector("#g4SetupBox");
        if (box) box.style.display = "block";
        errEl.textContent = "Please paste your Google Apps Script Web App URL first.";
        errEl.style.display = "block";
        return;
      }

      btn.disabled = true;
      btn.textContent = "Verifying with Google Sheet...";
      try {
        const resp = await callApi({
          action: "login",
          username: username,
          password: password
        });
        if (!resp || !resp.ok) {
          throw new Error((resp && resp.error) || "Invalid username or password.");
        }
        const session = saveSession(resp.token, resp.user, resp.sheetUrl);
        overlay.querySelector("#g4PasswordInput").value = "";
        onAuthenticated(session, true);
      } catch (err) {
        errEl.textContent = err.message || String(err);
        errEl.style.display = "block";
      } finally {
        btn.disabled = false;
        btn.textContent = "Sign In →";
      }
    });

    return overlay;
  }

  function resetExamTimerAfterUnlock() {
    if (isHubPage) return;
    try {
      // Reset elapsed seconds so time spent on the login screen never counts against the student
      if (typeof submitted !== "undefined" && !submitted && typeof secondsElapsed !== "undefined") {
        // eslint-disable-next-line no-undef
        secondsElapsed = 0;
        const pill = document.getElementById("timerPill");
        if (pill) {
          const cur = pill.textContent || "";
          if (cur.includes("/")) {
            const targetPart = cur.split("/")[1].trim();
            pill.textContent = `Time: 00:00 / ${targetPart}`;
          } else {
            pill.textContent = "Time: 00:00";
          }
        }
      }
    } catch (e) { /* ignore */ }
  }

  function injectExamUserControls(session) {
    if (isHubPage) return;
    const stats = document.querySelector(".topbar-stats") || document.querySelector(".topbar-inner");
    if (stats && !document.getElementById("g4ExamUserBar")) {
      const bar = document.createElement("div");
      bar.id = "g4ExamUserBar";
      bar.className = "g4-user-bar";
      const roleIcon = session.user.role === "admin" ? "🛡️" : "👤";
      bar.innerHTML = `
        <a class="g4-user-chip" href="${getRootPrefix()}index.html">&larr; Portal Hub</a>
        <span class="g4-user-chip">${roleIcon} ${escapeHtml(session.user.displayName)}</span>
        <button type="button" class="g4-user-chip" id="g4ExamLogoutBtn">Sign Out</button>
      `;
      stats.appendChild(bar);
      bar.querySelector("#g4ExamLogoutBtn").addEventListener("click", () => {
        clearSession();
        window.location.reload();
      });
    }

    const existingBanner = document.getElementById("g4AdminPreviewBanner");
    if (existingBanner) existingBanner.remove();

    if (session.user.role === "admin") {
      const main = document.querySelector("main.container") || document.body;
      const banner = document.createElement("div");
      banner.id = "g4AdminPreviewBanner";
      banner.className = "g4-admin-banner";
      banner.innerHTML = `
        <div class="g4-admin-banner-inner">
          <span>🛡️ <strong>Admin Preview Mode:</strong> Viewing as <strong>${escapeHtml(session.user.displayName)}</strong>. Test runs will not affect student averages.</span>
          <label style="display:inline-flex; align-items:center; gap:6px; cursor:pointer; font-weight:700;">
            <input type="checkbox" id="g4AdminRecordToggle" />
            Record this attempt to Sheet anyway
          </label>
        </div>
      `;
      main.parentNode.insertBefore(banner, main);
    }
  }

  function escapeHtml(s) {
    return String(s || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function collectExamAttemptPayload(session) {
    const relPath = getExamRelPath();
    const rawTitle = document.title || relPath;
    const track = detectTrack(relPath, rawTitle);
    const examDate = detectExamDate(relPath);

    const qs = (typeof QUESTIONS !== "undefined" && Array.isArray(QUESTIONS)) ? QUESTIONS : [];
    const ans = (typeof answers !== "undefined" && Array.isArray(answers)) ? answers : [];
    const elapsed = (typeof secondsElapsed !== "undefined") ? Number(secondsElapsed || 0) : 0;
    const letters = ["A", "B", "C", "D", "E", "F"];

    let score = 0;
    let totalMc = 0;
    const domainBreakdown = {};
    const missedNums = [];
    const detailedAnswers = [];
    let essayText = "";

    qs.forEach((q, idx) => {
      const qNum = q.id || q.uid || (idx + 1);
      if (q.type === "essay") {
        essayText = String(ans[idx] || "").trim();
        return;
      }
      if (typeof q.correct !== "number") return;

      totalMc++;
      const dom = q.domain || q.divisionLabel || "General";
      if (!domainBreakdown[dom]) domainBreakdown[dom] = { correct: 0, total: 0 };
      domainBreakdown[dom].total++;

      const picked = ans[idx];
      const isRight = picked === q.correct;
      if (isRight) {
        score++;
        domainBreakdown[dom].correct++;
      } else {
        missedNums.push(`#${qNum}`);
      }

      const pickedLabel = (picked === null || picked === undefined || !q.options || !q.options[picked])
        ? "Not answered"
        : `${letters[picked] || ""}. ${htmlToReadableText(q.options[picked])}`;
      const correctLabel = (q.options && q.options[q.correct])
        ? `${letters[q.correct] || ""}. ${htmlToReadableText(q.options[q.correct])}`
        : String(q.correct);

      detailedAnswers.push({
        q: qNum,
        domain: dom,
        standard: q.standard || q.topic || "",
        prompt: htmlToReadableText(q.prompt).slice(0, 220),
        picked: pickedLabel,
        correct: correctLabel,
        isCorrect: isRight
      });
    });

    // If CML combined exam has activeMode ("E4" or "P4"), annotate title
    let titleWithMode = rawTitle;
    if (typeof activeMode !== "undefined" && activeMode && activeMode !== "ALL") {
      titleWithMode = `${rawTitle} [${activeMode} Division]`;
    }

    // Check if ELA rubric selects exist on page
    let essayRubricScore = null;
    let essayRubric = null;
    const rubricSelects = document.querySelectorAll("select[data-rubric]");
    if (rubricSelects.length > 0 && essayText) {
      // Leave null on initial student submit so Admin knows essay awaits parent rubric grading
      essayRubricScore = null;
      essayRubric = null;
    }

    const pct = totalMc > 0 ? Math.round((score / totalMc) * 100) : 0;
    return {
      attemptId: `att_${Date.now()}_${Math.floor(Math.random() * 9000 + 1000)}`,
      submittedAt: new Date().toLocaleString("sv-SE").replace("T", " "),
      username: session.user.username,
      displayName: session.user.displayName,
      role: session.user.role,
      track: track,
      examDate: examDate,
      examTitle: titleWithMode,
      examPath: relPath,
      score: score,
      totalQuestions: totalMc,
      percent: pct,
      timeSeconds: elapsed,
      timeFormatted: formatSeconds(elapsed),
      missedQuestions: missedNums.length ? missedNums.join(", ") : "None (100%)",
      domainBreakdown: domainBreakdown,
      answers: detailedAnswers,
      essayText: essayText,
      essayRubricScore: essayRubricScore,
      essayRubric: essayRubric
    };
  }

  function showSaveStatusInHero(text, bg) {
    const heroFirstCol = document.querySelector(".score-hero > div:first-child");
    if (!heroFirstCol) return;
    let badge = document.getElementById("g4SaveStatusBadge");
    if (!badge) {
      badge = document.createElement("div");
      badge.id = "g4SaveStatusBadge";
      badge.className = "g4-save-status";
      heroFirstCol.appendChild(badge);
    }
    badge.textContent = text;
    if (bg) badge.style.background = bg;
  }

  function attachElaRubricSaveButton(attemptId) {
    const session = getStoredSession();
    if (!session || session.user.role !== "admin") return;
    const rubricSelects = document.querySelectorAll("select[data-rubric]");
    if (!rubricSelects.length) return;

    const totalBox = document.getElementById("rubricTotalBox") || rubricSelects[0].closest(".review-card");
    if (!totalBox || document.getElementById("g4SaveRubricBtn")) return;

    const wrap = document.createElement("div");
    wrap.style.marginTop = "12px";
    wrap.innerHTML = `
      <button type="button" id="g4SaveRubricBtn" class="btn btn-primary" style="background:#0f766e; color:#fff;">
        Save Parent Rubric Score to Google Sheet
      </button>
      <span id="g4SaveRubricMsg" style="margin-left:10px; font-size:13px; font-weight:700;"></span>
    `;
    totalBox.after(wrap);

    wrap.querySelector("#g4SaveRubricBtn").addEventListener("click", async () => {
      const btn = wrap.querySelector("#g4SaveRubricBtn");
      const msg = wrap.querySelector("#g4SaveRubricMsg");
      let sum = 0;
      const criteria = [];
      rubricSelects.forEach((sel, i) => {
        const val = Number(sel.value || 0);
        sum += val;
        criteria.push({ criterion: i + 1, score: val });
      });
      btn.disabled = true;
      msg.textContent = "Saving...";
      try {
        const resp = await callApi({
          action: "gradeEssay",
          token: session.token,
          attemptId: attemptId,
          essayRubricScore: sum,
          essayRubric: criteria
        });
        if (!resp || !resp.ok) throw new Error((resp && resp.error) || "Failed to save rubric.");
        msg.style.color = "#15803d";
        msg.textContent = `✓ Saved ${sum} / ${rubricSelects.length * 4} to Google Sheet!`;
      } catch (e) {
        msg.style.color = "#b91c1c";
        msg.textContent = e.message;
      } finally {
        btn.disabled = false;
      }
    });
  }

  function hookExamFinalize() {
    if (isHubPage) return;
    if (typeof window.finalizeExam !== "function" || window.finalizeExam.__g4Wrapped) return;

    const originalFinalize = window.finalizeExam;
    const wrapped = function () {
      const result = originalFinalize.apply(this, arguments);
      const session = getStoredSession();
      if (!session) return result;

      if (session.user.role === "admin") {
        const toggle = document.getElementById("g4AdminRecordToggle");
        if (!toggle || !toggle.checked) {
          showSaveStatusInHero("🛡️ Admin Preview — Score not recorded to student gradebook", "rgba(217, 119, 6, 0.35)");
          return result;
        }
      }

      const attempt = collectExamAttemptPayload(session);
      addLocalCachedAttempt(attempt);
      showSaveStatusInHero("⏳ Saving score to Google Sheet...", "rgba(255, 255, 255, 0.2)");

      callApi({
        action: "submitAttempt",
        token: session.token,
        attempt: attempt
      }).then((resp) => {
        if (resp && resp.ok) {
          showSaveStatusInHero(`✓ Score saved for ${session.user.displayName}`, "rgba(21, 128, 61, 0.55)");
          attachElaRubricSaveButton(attempt.attemptId);
        } else {
          throw new Error((resp && resp.error) || "Save failed");
        }
      }).catch(() => {
        const q = getPendingQueue();
        q.push(attempt);
        setPendingQueue(q);
        showSaveStatusInHero("⚠ Saved offline on this device — will sync to Google Sheet automatically", "rgba(217, 119, 6, 0.55)");
      });

      return result;
    };
    wrapped.__g4Wrapped = true;
    window.finalizeExam = wrapped;

    // Re-bind confirmSubmitBtn if it attached a direct reference to originalFinalize,
    // note: existing exams call finalizeExam() by global name inside an arrow function, so window.finalizeExam override works directly!
  }

  function unlockPage(session, wasFreshLogin) {
    const overlay = document.getElementById("g4AuthOverlay");
    if (overlay) overlay.classList.add("hidden");
    document.body.classList.add("g4-unlocked");
    if (wasFreshLogin) {
      resetExamTimerAfterUnlock();
    }
    injectExamUserControls(session);
    hookExamFinalize();
    flushPendingAttempts();

    window.dispatchEvent(new CustomEvent("g4:authenticated", { detail: { session: session } }));
  }

  function onAuthenticated(session, wasFreshLogin) {
    unlockPage(session, wasFreshLogin);
  }

  async function initAuth() {
    injectStyles();
    const overlay = buildAuthOverlay();
    const existing = getStoredSession();
    const url = getAppsScriptUrl();

    if (existing && url) {
      // Optimistically unlock immediately if session was verified recently, then re-verify in background
      unlockPage(existing, false);
      try {
        const check = await callApi({ action: "me", token: existing.token });
        if (!check || !check.ok) {
          clearSession();
          document.body.classList.remove("g4-unlocked");
          overlay.classList.remove("hidden");
        } else {
          saveSession(existing.token, check.user, check.sheetUrl);
          window.dispatchEvent(new CustomEvent("g4:session-verified", { detail: { session: getStoredSession() } }));
        }
      } catch (e) {
        // Keep cached session active if transient network hiccup so iPad exam isn't interrupted mid-question
      }
    } else {
      // Stay locked and hold timer at 0 while waiting for login
      document.body.classList.remove("g4-unlocked");
      overlay.classList.remove("hidden");
    }
  }

  // Expose helper API for index.html Hub & Admin Dashboard
  window.G4Portal = {
    getSession: getStoredSession,
    clearSession: clearSession,
    getAppsScriptUrl: getAppsScriptUrl,
    setAppsScriptUrl: setAppsScriptUrl,
    callApi: callApi,
    getLocalCachedAttempts: getLocalCachedAttempts,
    flushPendingAttempts: flushPendingAttempts,
    formatSeconds: formatSeconds
  };

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", initAuth);
  } else {
    initAuth();
  }
})();
