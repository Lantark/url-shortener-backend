"use strict";
const input = document.querySelector("#address");
const apply = document.querySelector("#apply");
const statusLine = document.querySelector("#status");
const localDocs = document.querySelector("#local");
const key = "lr6.shortener.docs.origin";
let spec;
let active;

function notify(message, state = "") {
  statusLine.textContent = message;
  statusLine.dataset.state = state;
}

function originOf(text) {
  const value = text.trim();
  const url = new URL(value.includes("://") ? value : "http://" + value);
  if (!["http:", "https:"].includes(url.protocol) || url.pathname !== "/"
      || url.username || url.password || url.search || url.hash) {
    throw new Error("Invalid server");
  }
  return url.origin;
}

function render(origin) {
  input.value = origin;
  if (origin === active) return;
  const config = structuredClone(spec);
  config.servers = [{url: origin}];
  document.querySelector("#swagger-ui").replaceChildren();
  SwaggerUIBundle({
    dom_id: "#swagger-ui", spec: config, validatorUrl: null,
    deepLinking: false, docExpansion: "list", defaultModelsExpandDepth: 0,
    presets: [SwaggerUIBundle.presets.apis], layout: "BaseLayout",
    queryConfigEnabled: false, persistAuthorization: false
  });
  active = origin;
  localDocs.href = origin + "/docs";
}

document.querySelector("#connect").addEventListener("submit", async event => {
  event.preventDefault();
  let server;
  try {
    server = originOf(input.value);
  } catch {
    notify("Введите адрес без пути, например http://127.0.0.1:8001. Сейчас выбран " + active, "error");
    return;
  }
  render(server);
  try { localStorage.setItem(key, server); } catch { /* Хранилище может быть недоступно. */ }
  apply.disabled = true;
  notify("Проверяем /health…");
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 5000);
  try {
    const r = await fetch(server + "/health", {
      signal: controller.signal, cache: "no-store", credentials: "omit"
    });
    if (!r.ok || (await r.json()).status !== "ok") throw new Error("health");
    notify("Сервер доступен · " + server, "ok");
  } catch {
    notify("Нет ответа от " + server + ". Проверьте порт, CORS и разрешение браузера на локальную сеть.", "error");
  } finally {
    clearTimeout(timeout);
    apply.disabled = false;
  }
});

input.addEventListener("input", () => {
  if (active) notify("Для смены адреса нажмите кнопку. Сейчас выбран " + active);
});

async function start() {
  try {
    const response = await fetch("./openapi.json", {cache: "no-store"});
    if (!response.ok) throw new Error(response.status);
    spec = await response.json();
    const version = document.querySelector("#version");
    version.textContent = "v" + spec.info.version + "  /  OpenAPI " + spec.openapi;
    version.hidden = false;
    let server = spec.servers[0].url;
    try {
      const saved = localStorage.getItem(key);
      if (saved) server = originOf(saved);
    } catch { /* Оставляем адрес из спецификации. */ }
    render(server);
    notify("Выбран " + server + ". Соединение ещё не проверено.");
    apply.disabled = false;
  } catch (err) {
    console.error(err);
    notify("Ошибка загрузки Swagger UI. Проверьте файлы сайта и откройте страницу через HTTP.", "error");
  }
}
start();
