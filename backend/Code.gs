/**
 * Grade 4 Practice Portal — Google Apps Script Backend (Code.gs)
 * Bound to Google Sheet: "Grade 4 Practice Portal — Users & Scores"
 * Spreadsheet ID: 1b8h4s3gTT5O5ViZXfW9OrdgzJIFGr64lhws1Z85rpXU
 *
 * ONE-TIME DEPLOYMENT (60 seconds):
 * 1. Open https://docs.google.com/spreadsheets/d/1b8h4s3gTT5O5ViZXfW9OrdgzJIFGr64lhws1Z85rpXU/edit
 * 2. Click Extensions -> Apps Script
 * 3. Replace any code in Code.gs with this entire file and click Save (Ctrl+S / Cmd+S)
 * 4. Click Deploy -> New deployment -> Select type (gear icon) -> Web app
 *    - Description: Grade 4 Portal API
 *    - Execute as: Me
 *    - Who has access: Anyone
 * 5. Click Deploy, authorize access to your Sheet, and copy the Web app URL (ends in /exec).
 */

const SPREADSHEET_ID = "1b8h4s3gTT5O5ViZXfW9OrdgzJIFGr64lhws1Z85rpXU";
const TOKEN_TTL_MS = 7 * 24 * 60 * 60 * 1000; // 7 days

const USERS_SHEET = "Users";
const ATTEMPTS_SHEET = "Attempts";

const ATTEMPT_COLUMNS = [
  "AttemptID",
  "SubmittedAt",
  "Username",
  "DisplayName",
  "Role",
  "Track",
  "ExamDate",
  "ExamTitle",
  "ExamPath",
  "Score",
  "TotalQuestions",
  "Percent",
  "TimeSeconds",
  "TimeFormatted",
  "MissedQuestions",
  "DomainBreakdownJSON",
  "AnswersJSON",
  "EssayText",
  "EssayRubricScore",
  "EssayRubricJSON"
];

function doGet() {
  return jsonResponse({
    ok: true,
    service: "Grade 4 Practice Portal API",
    spreadsheetId: SPREADSHEET_ID,
    status: "ready"
  });
}

function doPost(e) {
  try {
    const raw = (e && e.postData && e.postData.contents) ? e.postData.contents : "{}";
    const body = JSON.parse(raw);
    const action = String(body.action || "").trim();

    if (action === "ping") {
      return jsonResponse({ ok: true, status: "ready" });
    }
    if (action === "login") {
      return handleLogin(body);
    }

    // All other actions require a valid signed session token
    const session = verifyToken(body.token);
    if (!session) {
      return jsonResponse({ ok: false, code: "UNAUTHORIZED", error: "Session expired or invalid. Please sign in again." });
    }

    // Re-check that the user is still active in Users sheet
    const activeUser = findUserRecord(session.username);
    if (!activeUser || !activeUser.active) {
      return jsonResponse({ ok: false, code: "UNAUTHORIZED", error: "Account is no longer active." });
    }

    if (action === "me") {
      return jsonResponse({
        ok: true,
        user: {
          username: activeUser.username,
          displayName: activeUser.displayName,
          role: activeUser.role
        },
        sheetUrl: "https://docs.google.com/spreadsheets/d/" + SPREADSHEET_ID + "/edit"
      });
    }

    if (action === "submitAttempt") {
      return handleSubmitAttempt(activeUser, body.attempt || {});
    }

    if (action === "myAttempts") {
      return handleGetAttempts(activeUser, false);
    }

    if (action === "adminDashboard") {
      if (activeUser.role !== "admin") {
        return jsonResponse({ ok: false, code: "FORBIDDEN", error: "Admin access required." });
      }
      return handleGetAttempts(activeUser, true);
    }

    if (action === "gradeEssay") {
      if (activeUser.role !== "admin") {
        return jsonResponse({ ok: false, code: "FORBIDDEN", error: "Admin access required." });
      }
      return handleGradeEssay(body);
    }

    return jsonResponse({ ok: false, error: "Unknown action: " + action });
  } catch (err) {
    return jsonResponse({ ok: false, error: String(err && err.message ? err.message : err) });
  }
}

function getSpreadsheet() {
  return SpreadsheetApp.openById(SPREADSHEET_ID);
}

function ensureSheets() {
  const ss = getSpreadsheet();
  let users = ss.getSheetByName(USERS_SHEET);
  if (!users) {
    users = ss.insertSheet(USERS_SHEET);
    users.appendRow(["Username", "Password", "Role", "DisplayName", "Active", "LastLoginAt"]);
  }
  let attempts = ss.getSheetByName(ATTEMPTS_SHEET);
  if (!attempts) {
    attempts = ss.insertSheet(ATTEMPTS_SHEET);
    attempts.appendRow(ATTEMPT_COLUMNS);
  }
  return { ss: ss, users: users, attempts: attempts };
}

function findUserRecord(usernameInput, updateLoginTimestamp) {
  const target = String(usernameInput || "").trim().toLowerCase();
  if (!target) return null;

  const sheets = ensureSheets();
  const usersSheet = sheets.users;
  const rows = usersSheet.getDataRange().getValues();
  for (let r = 1; r < rows.length; r++) {
    const row = rows[r];
    const uname = String(row[0] || "").trim();
    if (uname && uname.toLowerCase() === target) {
      const activeRaw = String(row[4] === undefined || row[4] === "" ? "TRUE" : row[4]).trim().toUpperCase();
      const isActive = activeRaw !== "FALSE" && activeRaw !== "0" && activeRaw !== "NO";
      const roleRaw = String(row[2] || "student").trim().toLowerCase();
      const role = roleRaw === "admin" ? "admin" : "student";
      const displayName = String(row[3] || uname).trim() || uname;

      if (updateLoginTimestamp && isActive) {
        usersSheet.getRange(r + 1, 6).setValue(formatTimestamp(new Date()));
      }
      return {
        rowNumber: r + 1,
        username: uname,
        password: String(row[1] || ""),
        role: role,
        displayName: displayName,
        active: isActive
      };
    }
  }
  return null;
}

function handleLogin(body) {
  const username = String(body.username || "").trim();
  const password = String(body.password || "");
  if (!username || !password) {
    return jsonResponse({ ok: false, error: "Please enter both username and password." });
  }

  const user = findUserRecord(username, false);
  if (!user || !user.active) {
    return jsonResponse({ ok: false, error: "Invalid username or password." });
  }

  if (!constantTimeEquals(user.password, password)) {
    return jsonResponse({ ok: false, error: "Invalid username or password." });
  }

  findUserRecord(username, true);
  const token = issueToken(user.username, user.role, user.displayName);

  return jsonResponse({
    ok: true,
    token: token,
    user: {
      username: user.username,
      displayName: user.displayName,
      role: user.role
    },
    sheetUrl: "https://docs.google.com/spreadsheets/d/" + SPREADSHEET_ID + "/edit"
  });
}

function handleSubmitAttempt(user, attempt) {
  const lock = LockService.getScriptLock();
  lock.waitLock(15000);
  try {
    const sheets = ensureSheets();
    const attemptsSheet = sheets.attempts;

    const attemptId = String(attempt.attemptId || ("att_" + new Date().getTime() + "_" + Math.floor(Math.random() * 9000 + 1000)));

    // Idempotency check so offline retry queues never insert duplicate rows
    const lastRow = attemptsSheet.getLastRow();
    if (lastRow >= 2) {
      const existingIds = attemptsSheet.getRange(2, 1, lastRow - 1, 1).getValues();
      for (let i = 0; i < existingIds.length; i++) {
        if (String(existingIds[i][0]) === attemptId) {
          return jsonResponse({ ok: true, attemptId: attemptId, duplicate: true });
        }
      }
    }

    const score = Number(attempt.score || 0);
    const total = Number(attempt.totalQuestions || 0);
    const pct = total > 0 ? Math.round((score / total) * 100) : Number(attempt.percent || 0);
    const timeSec = Number(attempt.timeSeconds || 0);

    const rowData = [
      attemptId,
      String(attempt.submittedAt || formatTimestamp(new Date())),
      user.username,
      user.displayName,
      user.role,
      String(attempt.track || ""),
      String(attempt.examDate || ""),
      String(attempt.examTitle || ""),
      String(attempt.examPath || ""),
      score,
      total,
      pct,
      timeSec,
      String(attempt.timeFormatted || formatSeconds(timeSec)),
      String(attempt.missedQuestions || ""),
      typeof attempt.domainBreakdown === "string" ? attempt.domainBreakdown : JSON.stringify(attempt.domainBreakdown || {}),
      typeof attempt.answers === "string" ? attempt.answers : JSON.stringify(attempt.answers || []),
      String(attempt.essayText || ""),
      attempt.essayRubricScore === undefined || attempt.essayRubricScore === null || attempt.essayRubricScore === "" ? "" : Number(attempt.essayRubricScore),
      typeof attempt.essayRubric === "string" ? attempt.essayRubric : (attempt.essayRubric ? JSON.stringify(attempt.essayRubric) : "")
    ];

    attemptsSheet.appendRow(rowData);
    return jsonResponse({ ok: true, attemptId: attemptId });
  } finally {
    lock.releaseLock();
  }
}

function handleGetAttempts(user, includeAllUsers) {
  const sheets = ensureSheets();
  const rows = sheets.attempts.getDataRange().getValues();
  const attempts = [];

  for (let r = 1; r < rows.length; r++) {
    const row = rows[r];
    if (!row[0]) continue;
    const rowUser = String(row[2] || "");
    if (!includeAllUsers && rowUser.toLowerCase() !== user.username.toLowerCase()) {
      continue;
    }
    attempts.push({
      attemptId: String(row[0] || ""),
      submittedAt: row[1] instanceof Date ? formatTimestamp(row[1]) : String(row[1] || ""),
      username: rowUser,
      displayName: String(row[3] || rowUser),
      role: String(row[4] || "student"),
      track: String(row[5] || ""),
      examDate: row[6] instanceof Date ? Utilities.formatDate(row[6], Session.getScriptTimeZone(), "yyyy-MM-dd") : String(row[6] || ""),
      examTitle: String(row[7] || ""),
      examPath: String(row[8] || ""),
      score: Number(row[9] || 0),
      totalQuestions: Number(row[10] || 0),
      percent: Number(row[11] || 0),
      timeSeconds: Number(row[12] || 0),
      timeFormatted: String(row[13] || ""),
      missedQuestions: String(row[14] || ""),
      domainBreakdown: safeParseJSON(row[15], {}),
      answers: safeParseJSON(row[16], []),
      essayText: String(row[17] || ""),
      essayRubricScore: row[18] === "" || row[18] === null || row[18] === undefined ? null : Number(row[18]),
      essayRubric: safeParseJSON(row[19], null)
    });
  }

  // Newest first
  attempts.reverse();

  let students = [];
  if (includeAllUsers) {
    const uRows = sheets.users.getDataRange().getValues();
    for (let i = 1; i < uRows.length; i++) {
      if (!uRows[i][0]) continue;
      students.push({
        username: String(uRows[i][0]),
        role: String(uRows[i][2] || "student").toLowerCase(),
        displayName: String(uRows[i][3] || uRows[i][0]),
        active: String(uRows[i][4] === "" ? "TRUE" : uRows[i][4]).toUpperCase() !== "FALSE",
        lastLoginAt: uRows[i][5] instanceof Date ? formatTimestamp(uRows[i][5]) : String(uRows[i][5] || "")
      });
    }
  }

  return jsonResponse({
    ok: true,
    attempts: attempts,
    students: students,
    sheetUrl: "https://docs.google.com/spreadsheets/d/" + SPREADSHEET_ID + "/edit"
  });
}

function handleGradeEssay(body) {
  const targetId = String(body.attemptId || "").trim();
  if (!targetId) {
    return jsonResponse({ ok: false, error: "Missing attemptId." });
  }

  const lock = LockService.getScriptLock();
  lock.waitLock(10000);
  try {
    const sheets = ensureSheets();
    const attemptsSheet = sheets.attempts;
    const rows = attemptsSheet.getDataRange().getValues();
    for (let r = 1; r < rows.length; r++) {
      if (String(rows[r][0]) === targetId) {
        const rubricScore = Number(body.essayRubricScore || 0);
        const rubricJson = typeof body.essayRubric === "string" ? body.essayRubric : JSON.stringify(body.essayRubric || {});
        attemptsSheet.getRange(r + 1, 19).setValue(rubricScore);
        attemptsSheet.getRange(r + 1, 20).setValue(rubricJson);
        return jsonResponse({ ok: true, attemptId: targetId, essayRubricScore: rubricScore });
      }
    }
    return jsonResponse({ ok: false, error: "Attempt not found: " + targetId });
  } finally {
    lock.releaseLock();
  }
}

function getSigningSecret() {
  const props = PropertiesService.getScriptProperties();
  let secret = props.getProperty("PORTAL_HMAC_SECRET");
  if (!secret) {
    secret = Utilities.getUuid() + "-" + Utilities.getUuid();
    props.setProperty("PORTAL_HMAC_SECRET", secret);
  }
  return secret;
}

function issueToken(username, role, displayName) {
  const payloadObj = {
    u: username,
    r: role,
    d: displayName,
    exp: new Date().getTime() + TOKEN_TTL_MS
  };
  const payloadB64 = Utilities.base64EncodeWebSafe(JSON.stringify(payloadObj));
  const sigBytes = Utilities.computeHmacSha256Signature(payloadB64, getSigningSecret());
  const sigB64 = Utilities.base64EncodeWebSafe(sigBytes);
  return payloadB64 + "." + sigB64;
}

function verifyToken(token) {
  if (!token || typeof token !== "string" || token.indexOf(".") === -1) return null;
  const parts = token.split(".");
  if (parts.length !== 2) return null;
  const payloadB64 = parts[0];
  const sigB64 = parts[1];

  const expectedSig = Utilities.base64EncodeWebSafe(
    Utilities.computeHmacSha256Signature(payloadB64, getSigningSecret())
  );
  if (!constantTimeEquals(sigB64, expectedSig)) return null;

  try {
    const jsonStr = Utilities.newBlob(Utilities.base64DecodeWebSafe(payloadB64)).getDataAsString();
    const data = JSON.parse(jsonStr);
    if (!data || !data.u || !data.exp || new Date().getTime() > Number(data.exp)) {
      return null;
    }
    return { username: data.u, role: data.r, displayName: data.d };
  } catch (e) {
    return null;
  }
}

function constantTimeEquals(a, b) {
  const sa = String(a || "");
  const sb = String(b || "");
  if (sa.length !== sb.length) return false;
  let diff = 0;
  for (let i = 0; i < sa.length; i++) {
    diff |= sa.charCodeAt(i) ^ sb.charCodeAt(i);
  }
  return diff === 0;
}

function safeParseJSON(raw, fallback) {
  if (!raw) return fallback;
  try {
    return typeof raw === "object" ? raw : JSON.parse(String(raw));
  } catch (e) {
    return fallback;
  }
}

function formatTimestamp(d) {
  return Utilities.formatDate(d, Session.getScriptTimeZone() || "America/New_York", "yyyy-MM-dd HH:mm:ss");
}

function formatSeconds(sec) {
  const s = Math.max(0, Math.floor(Number(sec) || 0));
  const m = String(Math.floor(s / 60)).padStart(2, "0");
  const r = String(s % 60).padStart(2, "0");
  return m + ":" + r;
}

function jsonResponse(obj) {
  return ContentService
    .createTextOutput(JSON.stringify(obj))
    .setMimeType(ContentService.MimeType.JSON);
}
