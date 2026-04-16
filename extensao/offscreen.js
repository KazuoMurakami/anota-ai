// Roda dentro do offscreen document. Captura audio da aba via streamId
// e envia o .webm pro servidor local quando o usuario clica "parar".

const URL_SERVIDOR = "http://localhost:8765/upload";

let recorder = null;
let chunks = [];
let streamAtual = null;
let tituloAba = "gravacao";

async function iniciar(streamId, titulo) {
  if (recorder) throw new Error("Ja existe uma gravacao em andamento.");
  tituloAba = titulo || "gravacao";

  streamAtual = await navigator.mediaDevices.getUserMedia({
    audio: {
      mandatory: {
        chromeMediaSource: "tab",
        chromeMediaSourceId: streamId
      }
    },
    video: false
  });

  // Mantem o audio tocando na aba (senao o usuario para de ouvir)
  const ctx = new AudioContext();
  const fonte = ctx.createMediaStreamSource(streamAtual);
  fonte.connect(ctx.destination);

  chunks = [];
  recorder = new MediaRecorder(streamAtual, { mimeType: "audio/webm;codecs=opus" });
  recorder.ondataavailable = (e) => { if (e.data.size > 0) chunks.push(e.data); };
  recorder.onstop = enviar;
  recorder.start(1000); // emite chunk a cada 1s (nao envia ainda, so acumula)
}

async function enviar() {
  const blob = new Blob(chunks, { type: "audio/webm" });
  chunks = [];

  const tituloLimpo = (tituloAba || "gravacao")
    .replace(/[^\p{L}\p{N}\s._-]/gu, "")
    .slice(0, 60)
    .trim()
    .replace(/\s+/g, "_") || "gravacao";

  const form = new FormData();
  form.append("arquivo", blob, `${tituloLimpo}.webm`);
  form.append("titulo", tituloLimpo);

  try {
    const resp = await fetch(URL_SERVIDOR, { method: "POST", body: form });
    const data = await resp.json().catch(() => ({}));
    await chrome.runtime.sendMessage({
      target: "popup",
      tipo: "finalizado",
      ok: resp.ok,
      data
    }).catch(() => {});
  } catch (e) {
    await chrome.runtime.sendMessage({
      target: "popup",
      tipo: "finalizado",
      ok: false,
      data: { erro: String(e.message || e) }
    }).catch(() => {});
  }

  if (streamAtual) streamAtual.getTracks().forEach((t) => t.stop());
  streamAtual = null;
  recorder = null;
}

function parar() {
  if (!recorder) return;
  recorder.stop();
}

chrome.runtime.onMessage.addListener((msg, _sender, sendResponse) => {
  if (msg.target !== "offscreen") return false;
  (async () => {
    try {
      if (msg.tipo === "iniciar") {
        await iniciar(msg.streamId, msg.tituloAba);
        sendResponse({ ok: true });
      } else if (msg.tipo === "parar") {
        parar();
        sendResponse({ ok: true });
      } else {
        sendResponse({ erro: "tipo desconhecido" });
      }
    } catch (e) {
      sendResponse({ erro: String(e.message || e) });
    }
  })();
  return true;
});
