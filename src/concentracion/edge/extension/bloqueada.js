const direccion = decodeURIComponent(location.hash.slice(1));
const pieza = (id) => document.getElementById(id);

function anfitrion() {
  try {
    const url = new URL(direccion);
    // Solo se vuelve a direcciones de internet, vengan de donde vengan.
    return /^https?:$/.test(url.protocol) ? url.hostname.replace(/^www\./, "") : "";
  } catch {
    return "";
  }
}

const HORA = new Intl.DateTimeFormat("es", { hour: "2-digit", minute: "2-digit" });
const DETALLES = {
  bloque: (hasta) => `Puedes descansar a las ${HORA.format(hasta)}.`,
  extra: () => "Ya puedes descansar cuando quieras.",
  pausa: () => "La sesión está en pausa y las webs siguen bloqueadas.",
  entre_bloques: () => "Se acabó el descanso.",
};

function pintar(estado) {
  const bloqueada = Boolean(estado?.bloquear) && Date.now() < estado.vence;
  document.body.classList.toggle("libre", !bloqueada);
  document.title = bloqueada ? "Bloqueada" : "Ya puedes entrar";
  pieza("rotulo").textContent = document.title;
  pieza("web").textContent = anfitrion() || "Esta web";
  pieza("detalle").textContent = bloqueada ? (DETALLES[estado.rotulo]?.(estado.hasta) ?? "") : "";
  pieza("abrir").textContent = "Abrir";
  pieza("abrir").hidden = bloqueada || !anfitrion();
}

const leer = () => chrome.storage.session.get("estado").then(({ estado }) => pintar(estado));

pieza("abrir").addEventListener("click", () => location.replace(direccion));
chrome.storage.session.onChanged.addListener(leer);
leer();
