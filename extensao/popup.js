const btnIniciar = document.getElementById("btnIniciar");
const btnParar = document.getElementById("btnParar");
const status = document.getElementById("status");
const dot = document.getElementById("indicador");

async function restaurar() {
  const { gravando } = await chrome.storage.local.get("gravando");
  aplicarEstado(!!gravando);
}

function aplicarEstado(gravando) {
  btnIniciar.disabled = gravando;
  btnParar.disabled = !gravando;
  dot.classList.toggle("ativo", gravando);
  status.textContent = gravando ? "Gravando..." : "Pronto.";
}

btnIniciar.addEventListener("click", async () => {
  status.textContent = "Iniciando...";
  const resp = await chrome.runtime.sendMessage({ target: "background", tipo: "iniciar" });
  if (resp && resp.ok) {
    await chrome.storage.local.set({ gravando: true });
    aplicarEstado(true);
  } else {
    status.textContent = "Erro: " + (resp?.erro || "desconhecido");
  }
});

btnParar.addEventListener("click", async () => {
  status.textContent = "Enviando para o servidor...";
  btnParar.disabled = true;
  const resp = await chrome.runtime.sendMessage({ target: "background", tipo: "parar" });
  if (!resp || !resp.ok) {
    status.textContent = "Erro ao parar: " + (resp?.erro || "desconhecido");
    return;
  }
  await chrome.storage.local.set({ gravando: false });
});

chrome.runtime.onMessage.addListener((msg) => {
  if (msg.target !== "popup") return;
  if (msg.tipo === "finalizado") {
    aplicarEstado(false);
    if (msg.ok) {
      status.textContent = "Enviado. Servidor vai transcrever em seguida.\nArquivo: " + (msg.data?.arquivo || "?");
    } else {
      status.textContent = "Falhou ao enviar: " + (msg.data?.erro || "servidor offline?");
    }
  }
});

restaurar();
