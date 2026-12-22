// Bloquea webs enteras mientras lo pide la aplicación. No lee el contenido de las páginas ni
// envía a ningún sitio lo que visitas: a la aplicación solo le llega el nombre de la web de tu
// lista que has intentado abrir.

const PUENTE = "com.concentracion.puente";
const REGLA = 1;
// Aunque la aplicación pida más, sin noticias suyas ningún bloqueo dura más que esto.
const CADUCIDAD_MAXIMA = 10 * 60 * 1000;
const LIBRE = { bloquear: false, webs: [], vence: 0, rotulo: "", hasta: null };

let estado = LIBRE;
let puerto = null;
const contados = new Map(); // pestaña → dirección que ya se ha contado

// El navegador apaga este programa cuando no hace nada: al volver recupera lo que había.
let cola = chrome.storage.session.get("estado").then(({ estado: guardado }) => {
  if (guardado) estado = guardado;
});

function enOrden(tarea) {
  cola = cola.then(tarea).catch((error) => console.error(error));
  return cola;
}

// Bloqueo

function webBloqueada(direccion) {
  if (!estado.bloquear || Date.now() >= estado.vence) return null;
  let anfitrion;
  try {
    const url = new URL(direccion);
    if (!/^https?:$/.test(url.protocol)) return null;
    anfitrion = url.hostname.replace(/\.$/, "");
  } catch {
    return null;
  }
  return estado.webs.find((web) => anfitrion === web || anfitrion.endsWith("." + web)) ?? null;
}

async function aplicar(nuevo) {
  const vence = Math.min(nuevo.vence ?? 0, Date.now() + CADUCIDAD_MAXIMA);
  const bloquear = nuevo.bloquear && nuevo.webs.length > 0 && vence > Date.now();
  estado = bloquear ? { ...nuevo, vence } : LIBRE;
  const regla = {
    id: REGLA,
    action: { type: "block" },
    // Solo la página: un vídeo incrustado en el campus virtual sigue funcionando.
    condition: { requestDomains: estado.webs, resourceTypes: ["main_frame"] },
  };
  await chrome.declarativeNetRequest.updateSessionRules({
    removeRuleIds: [REGLA],
    addRules: bloquear ? [regla] : [],
  });
  await chrome.storage.session.set({ estado });
  if (bloquear) {
    await chrome.alarms.create("caduca", { when: vence });
    await revisar();
  } else {
    await chrome.alarms.clear("caduca");
    contados.clear();
  }
}

async function revisar() {
  for (const pestana of await chrome.tabs.query({})) {
    const direccion = pestana.pendingUrl || pestana.url || "";
    if (webBloqueada(direccion)) await echar(pestana, direccion);
  }
}

async function echar(pestana, direccion) {
  // En InPrivate no se pueden abrir páginas de una extensión: queda el aviso del navegador.
  const pagina = chrome.runtime.getURL("bloqueada.html") + "#" + encodeURIComponent(direccion);
  try {
    await chrome.tabs.update(pestana.id, { url: pagina });
  } catch {
    // La pestaña ya no existe.
  }
}

// Las reglas del navegador no ven las webs que se sirven desde su propia copia guardada, como
// las que funcionan sin conexión. Por eso se vigilan también las pestañas.
chrome.webNavigation.onBeforeNavigate.addListener((datos) => {
  if (datos.frameId !== 0 || (datos.documentLifecycle ?? "active") !== "active") return;
  enOrden(async () => {
    const web = webBloqueada(datos.url);
    if (!web) return;
    contados.set(datos.tabId, datos.url);
    enviar({ tipo: "intento", web });
    const pestana = await chrome.tabs.get(datos.tabId).catch(() => null);
    if (pestana && !pestana.incognito) await echar(pestana, datos.url);
  });
});

chrome.webNavigation.onCommitted.addListener((datos) => {
  if (datos.frameId !== 0) return;
  enOrden(async () => {
    const web = webBloqueada(datos.url);
    if (!web) return;
    // Normalmente ya se contó al empezar a navegar.
    if (contados.get(datos.tabId) !== datos.url) enviar({ tipo: "intento", web });
    await echar({ id: datos.tabId }, datos.url);
  });
});

chrome.tabs.onActivated.addListener(({ tabId }) => {
  enOrden(async () => {
    const pestana = await chrome.tabs.get(tabId).catch(() => null);
    const direccion = pestana?.url ?? "";
    // En InPrivate la página de error conserva la dirección: ya está bloqueada.
    if (pestana && !pestana.incognito && webBloqueada(direccion)) await echar(pestana, direccion);
  });
});

chrome.tabs.onRemoved.addListener((pestana) => contados.delete(pestana));

// Conexión con la aplicación

function enviar(mensaje) {
  try {
    puerto?.postMessage(mensaje);
  } catch {
    // La conexión se acaba de cerrar y onDisconnect ya la rehace.
  }
}

async function saludar() {
  const inprivate = await chrome.extension.isAllowedIncognitoAccess();
  enviar({ tipo: "hola", version: chrome.runtime.getManifest().version, inprivate });
}

function conectar() {
  if (puerto) return;
  puerto = chrome.runtime.connectNative(PUENTE);
  puerto.onMessage.addListener((mensaje) => {
    if (mensaje.tipo === "conectada") saludar();
    else if (mensaje.tipo === "estado") enOrden(() => aplicar(mensaje));
    else if (mensaje.tipo === "reconectar") {
      // La aplicación está en otra carpeta: hay que lanzar el puente nuevo.
      puerto.disconnect();
      puerto = null;
      setTimeout(conectar, 500);
    } else if (mensaje.tipo === "recargar") recargar(mensaje.version);
  });
  puerto.onDisconnect.addListener(() => {
    void chrome.runtime.lastError; // sin leerlo, el navegador lo anota como fallo
    puerto = null;
  });
}

async function recargar(version) {
  // Una sola vez por versión: si los archivos no se han actualizado, no se insiste.
  const { recargada } = await chrome.storage.local.get("recargada");
  if (recargada === version || estado.bloquear) return;
  await chrome.storage.local.set({ recargada: version });
  chrome.runtime.reload();
}

chrome.alarms.onAlarm.addListener((alarma) => {
  if (alarma.name === "conectar") conectar();
  if (alarma.name === "caduca") {
    enOrden(async () => {
      if (Date.now() >= estado.vence) await aplicar(LIBRE);
    });
  }
});

// Estos avisos no hacen nada por sí mismos: sirven para que el navegador arranque este
// programa al abrirse o al instalar la extensión.
chrome.runtime.onStartup.addListener(() => {});
chrome.runtime.onInstalled.addListener(() => {});

// Si el puente falla o aún no está instalado, se reintenta cada medio minuto.
chrome.alarms.create("conectar", { periodInMinutes: 0.5 });
conectar();
