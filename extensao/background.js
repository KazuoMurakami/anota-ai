// Service worker: orquestra a captura. Nao captura diretamente (MV3 nao permite).
// Fluxo: popup -> background -> abre offscreen doc -> offscreen grava e envia.

const OFFSCREEN_URL = "offscreen.html";

async function garantirOffscreen() {
  const existe = await chrome.offscreen.hasDocument?.();
  if (existe) return;

  await chrome.offscreen.createDocument({
    url: OFFSCREEN_URL,
    reasons: ["USER_MEDIA"],
    justification: "Gravar audio da aba ativa via MediaRecorder."
  });
}

async function iniciarGravacao() {
  const [aba] = await chrome.tabs.query({ active: true, currentWindow: true });
  if (!aba) throw new Error("Nenhuma aba ativa encontrada.");

  // Pega o streamId que o offscreen doc vai usar pra capturar o audio.
  const streamId = await new Promise((resolve, reject) => {
    chrome.tabCapture.getMediaStreamId({ targetTabId: aba.id }, (id) => {
      if (chrome.runtime.lastError) return reject(chrome.runtime.lastError);
      resolve(id);
    });
  });

  await garantirOffscreen();

  await chrome.runtime.sendMessage({
    target: "offscreen",
    tipo: "iniciar",
    streamId,
    tituloAba: aba.title || "sem-titulo"
  });

  return { ok: true };
}

async function pararGravacao() {
  await chrome.runtime.sendMessage({ target: "offscreen", tipo: "parar" });
  return { ok: true };
}

chrome.runtime.onMessage.addListener((msg, _sender, sendResponse) => {
  if (msg.target !== "background") return false;

  (async () => {
    try {
      if (msg.tipo === "iniciar") sendResponse(await iniciarGravacao());
      else if (msg.tipo === "parar") sendResponse(await pararGravacao());
      else sendResponse({ erro: "tipo desconhecido" });
    } catch (e) {
      sendResponse({ erro: String(e.message || e) });
    }
  })();

  return true; // resposta assincrona
});
