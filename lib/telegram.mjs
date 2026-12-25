// Telegram delivery for the daily pipeline. Reads credentials from .env
// (never hard-coded). Sends nothing unless TELEGRAM_BOT_TOKEN + TELEGRAM_CHAT_ID
// are set. Bot API sendVideo supports files up to 50 MB — our clips are usually
// ~20-30 MB, but a longer multi-step video (7+ steps, real narration) can cross
// 50 MB and get a flat 413 from Telegram — confirmed live 2026-09-04, twice in
// a row for a 7-step listicle. sendVideo() now compresses and retries once
// instead of failing the whole render after 8 minutes of work.
import { readFileSync, existsSync, statSync } from "node:fs";
import { basename } from "node:path";
import { execFileSync } from "node:child_process";
import { request as httpsRequest } from "node:https";

// tiny .env loader (no external deps)
export function loadEnv(path = ".env") {
  const env = { ...process.env };
  if (existsSync(path)) {
    for (const raw of readFileSync(path, "utf8").split(/\r?\n/)) {
      const line = raw.trim();
      if (!line || line.startsWith("#")) continue;
      const i = line.indexOf("=");
      if (i === -1) continue;
      const key = line.slice(0, i).trim();
      let val = line.slice(i + 1).trim();
      if ((val.startsWith('"') && val.endsWith('"')) || (val.startsWith("'") && val.endsWith("'"))) val = val.slice(1, -1);
      env[key] = val;
    }
  }
  return env;
}

export function telegramConfig(env = loadEnv()) {
  const token = env.TELEGRAM_BOT_TOKEN;
  const chatId = env.TELEGRAM_CHAT_ID;
  // Owner directive, 2026-09-19, repeated: a finished VIDEO goes to the bot
  // chat, never to the channel. Reports and prompts may still go wherever
  // TELEGRAM_CHAT_ID points, so the video destination is its own setting
  // rather than a reinterpretation of that one. When it is unset the video
  // falls back to TELEGRAM_CHAT_ID, and verifyDelivery refuses that fallback
  // if it is not a private chat — so the rule holds either way.
  // The chat the bot has LEARNED wins over the configured one, because the
  // configured one is the channel and the owner asked for the bot instead
  // (2026-09-20). Resolved lazily to keep this module free of a cycle:
  // lib/bot-chat.mjs imports getUpdates from here.
  let reviewChatId = env.TELEGRAM_REVIEW_CHAT_ID;
  if (!reviewChatId) {
    try {
      const saved = JSON.parse(readFileSync(".telegram-bot-chat.json", "utf8"));
      if (saved?.id) reviewChatId = String(saved.id);
    } catch { /* not learned yet */ }
  }
  reviewChatId = reviewChatId || chatId;
  return { enabled: Boolean(token && chatId), token, chatId, reviewChatId };
}

// A CONFIGURED chat id is not a DELIVERABLE one. isReady() in lib/providers.mjs
// can only see that TELEGRAM_CHAT_ID is set to something, so a wrong value
// passes the provider plan and is not discovered until sendVideo — after a
// full render has already been paid for. news-scan run #109 (2026-09-19) lost
// three attempts that way to «Forbidden: the bot can't send messages to the
// bot»: the chat id pointed at a bot account.
//
// The classic way that happens is pasting the numeric prefix of the bot token
// (123456789:ABC... -> 123456789) as the chat id, which IS the bot's own id.
// getMe returns that id, so the case is detectable exactly, before any build.
//
// A network failure here is never treated as a bad chat id: it returns ok with
// a warning, so a blip in the Telegram API can never stop a production build.
export async function verifyDelivery({ token, chatId, requirePrivate = false }) {
  const target = String(chatId ?? "").trim();
  if (!token || !target) return { ok: false, reason: "TELEGRAM_BOT_TOKEN یا TELEGRAM_CHAT_ID تنظیم نشده است." };

  let me;
  try {
    me = await (await fetch(`https://api.telegram.org/bot${token}/getMe`)).json();
  } catch (e) {
    return { ok: true, warning: `صحت‌سنجی مقصد تلگرام انجام نشد (${e.message}) — ساخت ادامه می‌یابد.` };
  }
  if (!me?.ok) {
    return { ok: false, reason: `توکن ربات پذیرفته نشد: ${me?.description || "getMe failed"}. TELEGRAM_BOT_TOKEN را بررسی کنید.` };
  }

  const botId = String(me.result?.id ?? "");
  const botUser = me.result?.username ? `@${me.result.username}` : null;
  if (target === botId || (botUser && target.toLowerCase() === botUser.toLowerCase())) {
    return {
      ok: false,
      reason: `TELEGRAM_CHAT_ID روی خودِ ربات تنظیم شده است (${target}). تلگرام اجازه نمی‌دهد یک ربات به ربات پیام بفرستد، پس هیچ ویدیویی تحویل داده نمی‌شود. اگر عددِ پیش از «:» در TELEGRAM_BOT_TOKEN را به‌عنوان Chat ID گذاشته‌اید، همان اشتباه است. Chat ID باید شناسهٔ عددی خودتان یا @نام_کانال باشد. دستور «node get-chat-id.mjs» مقدار درست را نشان می‌دهد.`,
    };
  }

  let chat;
  try {
    chat = await (await fetch(`https://api.telegram.org/bot${token}/getChat?chat_id=${encodeURIComponent(target)}`)).json();
  } catch (e) {
    return { ok: true, warning: `صحت‌سنجی مقصد تلگرام انجام نشد (${e.message}) — ساخت ادامه می‌یابد.` };
  }
  if (!chat?.ok) {
    return {
      ok: false,
      reason: `تلگرام مقصد «${target}» را نپذیرفت: ${chat?.description || "getChat failed"}. ربات باید در آن گفت‌وگو/کانال عضو یا ادمین باشد. دستور «node get-chat-id.mjs» Chat ID درست را نشان می‌دهد.`,
    };
  }
  // Owner directive, 2026-09-19: a finished lesson goes to the BOT chat so a
  // person can watch it first. It never goes straight to a broadcast channel.
  // Publishing is a human decision, and a video that reaches a channel cannot
  // be un-published, so a channel destination is refused HERE — before the
  // build — rather than discovered once subscribers already have it.
  // Strictest form of the same directive: a lesson video must land in the
  // one-to-one chat with the bot. A group is not the channel, but it is not
  // the bot chat either, and the instruction named the bot.
  if (requirePrivate && chat.result?.type && chat.result.type !== "private") {
    const name = chat.result.title || target;
    return {
      ok: false,
      reason: `مقصد ویدیو «${name}» از نوع «${chat.result.type}» است، نه گفت‌وگوی خصوصی با ربات. طبق قانون پروژه، ویدیوی آماده فقط به گفت‌وگوی خودتان با ربات می‌رود تا اول ببینیدش. TELEGRAM_REVIEW_CHAT_ID را روی شناسهٔ عددی خودتان بگذارید؛ «node get-chat-id.mjs» آن را نشان می‌دهد.`,
      chat: chat.result,
    };
  }
  if (chat.result?.type === "channel") {
    const name = chat.result.title || target;
    return {
      ok: false,
      reason: `TELEGRAM_CHAT_ID به یک کانال اشاره می‌کند («${name}»). طبق قانون پروژه، ویدیوی آماده باید به گفت‌وگوی خصوصی با ربات برود تا اول بازبینی شود، نه مستقیم به کانال. Chat ID را روی گفت‌وگوی خودتان با ربات بگذارید؛ «node get-chat-id.mjs» آن را نشان می‌دهد. انتشار در کانال کار شماست، نه کار خودکار.`,
      chat: chat.result,
    };
  }
  return { ok: true, chat: chat.result };
}

export async function sendMessage({ token, chatId, text, disablePreview = false }) {
  const res = await fetch(`https://api.telegram.org/bot${token}/sendMessage`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      chat_id: chatId, text, parse_mode: "HTML",
      // a digest of links should read as a list, not as one giant link card
      disable_web_page_preview: disablePreview,
    }),
  });
  return res.json().catch(() => ({}));
}

export async function getUpdates({ token, offset, timeout = 50 }) {
  // `offset` is optional: a caller that only wants to LOOK at the queue omits
  // it, so nothing is confirmed and the real poller keeps its place. It used to
  // be interpolated unconditionally, so omitting it sent «offset=undefined»,
  // which Telegram rejects as a bad integer — the call came back ok:false and
  // this returned [], indistinguishable from an empty queue. That is why the
  // bot-chat discovery reported "no private chat has written to the bot yet"
  // for a chat that had in fact written (run #137, 2026-09-20).
  const params = new URLSearchParams({ timeout: String(timeout) });
  if (Number.isFinite(Number(offset)) && offset !== null && offset !== undefined && offset !== "") {
    params.set("offset", String(Number(offset)));
  }
  const res = await fetch(`https://api.telegram.org/bot${token}/getUpdates?${params}`);
  const json = await res.json().catch(() => ({ ok: false }));
  // A rejected call is not an empty queue, and a caller deciding whether a chat
  // exists must be able to tell them apart.
  if (!json.ok) throw new Error(`Telegram getUpdates failed: ${json.description || "unknown error"}`);
  return json.result || [];
}

// A file over Telegram's 50 MB bot-upload cap gets a flat, non-transient 413 —
// retrying the same file changes nothing, so this re-encodes once at a lower
// bitrate (video-only re-encode, audio copied through unchanged — narration
// stays exactly what was verified) and retries with the smaller file.
function compressForTelegram(file) {
  const out = file.replace(/\.mp4$/i, "") + "-tg-compressed.mp4";
  execFileSync("ffmpeg", [
    "-y", "-i", file,
    "-c:v", "libx264", "-b:v", "3000k", "-maxrate", "3200k", "-bufsize", "4000k",
    "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", out,
  ], { stdio: "pipe" });
  return out;
}

// Telegram uploads occasionally fail on a transient network hiccup; a scheduled
// run has nobody watching it, so retry with backoff before giving up.
export async function sendVideo(opts) {
  const attempts = opts.attempts ?? 3;
  let lastErr;
  let file = opts.file;
  let compressedOnce = false;
  for (let i = 0; i < attempts; i++) {
    try {
      return await sendVideoOnce({ ...opts, file });
    } catch (e) {
      lastErr = e;
      // A 413 is Telegram telling us the file itself is the problem — compress
      // once and use the smaller file for the remaining attempts, rather than
      // burning the whole retry budget resending something that can't work.
      if (!compressedOnce && /\(413\)/.test(e.message) && statSync(file).size > 45 * 1024 * 1024) {
        compressedOnce = true;
        try { file = compressForTelegram(file); continue; } catch { /* fall through to the normal retry/backoff below */ }
      }
      if (i < attempts - 1) await new Promise((r) => setTimeout(r, 4000 * (i + 1)));
    }
  }
  throw lastErr;
}

// A downloaded screenshot/broll-frame candidate, for the operator to eyeball
// on their phone and approve or reject — fetch-screens.mjs/fetch-broll.mjs
// only ever produce unverified candidates; this is how "a person looks" now
// happens over Telegram instead of requiring someone at the keyboard.
export async function sendPhoto({ token, chatId, file, caption }) {
  const form = new FormData();
  form.append("chat_id", chatId);
  if (caption) { form.append("caption", caption); form.append("parse_mode", "HTML"); }
  form.append("photo", new Blob([readFileSync(file)]), basename(file));

  const res = await fetch(`https://api.telegram.org/bot${token}/sendPhoto`, { method: "POST", body: form });
  const json = await res.json().catch(() => ({}));
  if (!res.ok || !json.ok) throw new Error(`Telegram sendPhoto failed (${res.status}): ${json.description || res.statusText}`);
  return json.result;
}

// A file the learner keeps (a flashcard deck for Anki, a PDF): sent as a document so Telegram does not recompress it.
export async function sendDocument({ token, chatId, file, caption }) {
  const form = new FormData();
  form.append("chat_id", chatId);
  if (caption) form.append("caption", caption);
  form.append("document", new Blob([readFileSync(file)]), basename(file));
  const res = await fetch(`https://api.telegram.org/bot${token}/sendDocument`, { method: "POST", body: form });
  const json = await res.json().catch(() => ({}));
  if (!res.ok || !json.ok) throw new Error(`Telegram sendDocument failed (${res.status}): ${json.description || res.statusText}`);
  return json.result;
}

// Audio, for auditioning a narration voice. sendAudio rather than sendVoice so
// Telegram keeps the caption and lets the file be scrubbed — a voice note plays
// once as a blob, which is no way to compare six takes of the same line.
export async function sendAudio({ token, chatId, file, caption, title }) {
  const form = new FormData();
  form.append("chat_id", chatId);
  if (caption) { form.append("caption", caption); form.append("parse_mode", "HTML"); }
  if (title) form.append("title", title);
  form.append("audio", new Blob([readFileSync(file)], { type: "audio/mpeg" }), basename(file));

  const res = await fetch(`https://api.telegram.org/bot${token}/sendAudio`, { method: "POST", body: form });
  const json = await res.json().catch(() => ({}));
  if (!res.ok || !json.ok) throw new Error(`Telegram sendAudio failed (${res.status}): ${json.description || res.statusText}`);
  return json.result;
}

// Cinematic exports can take over fetch's default header deadline after a large
// multipart upload. Use one TLS request with a bounded overall deadline; no
// retry or redirect (a timeout remains an ambiguous delivery outcome).
export async function postLongVideo(url, form, timeoutMs, requestFn = httpsRequest) {
  if (!Number.isInteger(timeoutMs) || timeoutMs < 1 || timeoutMs > 720000) throw new Error("Invalid Telegram upload deadline");
  const encoded = new Request(url, { method: "POST", body: form });
  const bytes = Buffer.from(await encoded.arrayBuffer());
  return await new Promise((resolve, reject) => {
    const req = requestFn(url, { method: "POST", signal: AbortSignal.timeout(timeoutMs),
      headers: { "content-type": encoded.headers.get("content-type"), "content-length": bytes.length } }, res => {
      const chunks = []; let size = 0;
      res.on("data", chunk => {
        size += chunk.length;
        if (size > 1024 * 1024) { req.destroy(new Error("Telegram response too large")); return; }
        chunks.push(chunk);
      });
      res.on("error", reject);
      res.on("aborted", () => reject(new Error("Telegram response aborted; delivery unverified")));
      res.on("end", () => {
        let json = {}; try { json = JSON.parse(Buffer.concat(chunks).toString("utf8")); } catch { /* fail closed */ }
        const status = res.statusCode || 0;
        resolve({ ok: status >= 200 && status < 300, status, statusText: res.statusMessage || "", json });
      });
    });
    req.on("error", reject);
    req.end(bytes);
  });
}

async function sendVideoOnce({ token, chatId, file, caption, uploadTimeoutMs }) {
  const buf = readFileSync(file);
  const form = new FormData();
  form.append("chat_id", chatId);
  if (caption) { form.append("caption", caption); form.append("parse_mode", "HTML"); }
  form.append("supports_streaming", "true");
  form.append("video", new Blob([buf], { type: "video/mp4" }), basename(file));

  const url = `https://api.telegram.org/bot${token}/sendVideo`;
  const res = uploadTimeoutMs ? await postLongVideo(url, form, uploadTimeoutMs)
    : await fetch(url, { method: "POST", body: form });
  const json = uploadTimeoutMs ? res.json : await res.json().catch(() => ({}));
  if (!res.ok || !json.ok) {
    throw new Error(`Telegram sendVideo failed (${res.status}): ${json.description || res.statusText}`);
  }
  return json.result;
}

// The owner sending a real screenshot as a photo message is the direct route
// PROJECT_RULES §14-د/14-ه already calls for when no official source has the
// image: getFile resolves the file_id Telegram gave the update to a path on
// their CDN, then that path is fetched for the actual bytes — two calls,
// because file_id alone is not a URL.
export async function downloadFile({ token, fileId }) {
  const meta = await fetch(`https://api.telegram.org/bot${token}/getFile?file_id=${fileId}`)
    .then((r) => r.json()).catch(() => ({}));
  if (!meta.ok || !meta.result?.file_path) {
    throw new Error(`Telegram getFile failed: ${meta.description || "no file_path returned"}`);
  }
  const res = await fetch(`https://api.telegram.org/file/bot${token}/${meta.result.file_path}`);
  if (!res.ok) throw new Error(`Telegram file download failed (${res.status})`);
  return { bytes: Buffer.from(await res.arrayBuffer()), filePath: meta.result.file_path };
}

// Telegram only lets a bot delete its OWN messages, and only within 48 hours.
// Past that the API refuses and the user has to remove it by hand.
export async function deleteMessage({ token, chatId, messageId }) {
  const res = await fetch(`https://api.telegram.org/bot${token}/deleteMessage`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ chat_id: chatId, message_id: messageId }),
  });
  const json = await res.json().catch(() => ({}));
  return { ok: !!json.ok, error: json.description || null };
}
