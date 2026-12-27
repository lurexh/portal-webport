/*! coi-serviceworker v0.1.7 - MIT License */
let coepCredentialless = false;
if (typeof window === 'undefined') {
  self.addEventListener("install", () => self.skipWaiting());
  self.addEventListener("activate", (event) => event.waitUntil(self.clients.claim()));
  self.addEventListener("fetch", (event) => {
    if (event.request.cache === "only-if-cached" && event.request.mode !== "same-origin") return;
    event.respondWith(
      fetch(event.request).then((response) => {
        if (response.status === 0) return response;
        const newHeaders = new Headers(response.headers);
        newHeaders.set("Cross-Origin-Embedder-Policy", coepCredentialless ? "credentialless" : "require-corp");
        newHeaders.set("Cross-Origin-Opener-Policy", "same-origin");
        return new Response(response.body, {
          status: response.status,
          statusText: response.statusText,
          headers: newHeaders,
        });
      }).catch(() => fetch(event.request))
    );
  });
} else {
  (() => {
    const RELOAD_KEY = "portalCoiReloads";
    try {
      if (window.crossOriginIsolated) {
        window.sessionStorage.removeItem(RELOAD_KEY);
        return;
      }
      if (window.location.protocol === "file:") return;
    } catch (e) {
      if (window.crossOriginIsolated || window.location.protocol === "file:") return;
    }
    const n = navigator;
    if (!n.serviceWorker) {
      console.warn("[coi] Service workers are unavailable; COOP/COEP isolation cannot be enabled automatically.");
      return;
    }
    let reloadScheduled = false;
    function reloadOnce(reason) {
      if (reloadScheduled) return;
      reloadScheduled = true;
      let count = 0;
      try {
        count = Number(window.sessionStorage.getItem(RELOAD_KEY) || 0) || 0;
        if (count >= 2) {
          console.error("[coi] Isolation still inactive after " + count + " reloads; refusing to loop.");
          return;
        }
        window.sessionStorage.setItem(RELOAD_KEY, String(count + 1));
      } catch (e) {}
      console.info("[coi] Reloading to activate isolation (" + reason + ")");
      window.location.reload();
    }
    const scriptEl = window.document.currentScript;
    const workerUrl = window.portalCoiWorkerUrl ||
      (scriptEl && scriptEl.src) ||
      new URL("coi-serviceworker.js", window.location.href).href;
    n.serviceWorker.addEventListener("controllerchange", () => reloadOnce("controllerchange"));
    n.serviceWorker.register(workerUrl).then((registration) => {
      registration.addEventListener("updatefound", () => reloadOnce("updatefound"));
      if (registration.active && !n.serviceWorker.controller) reloadOnce("active");
    }, (err) => {
      console.error("[coi] Service worker registration failed:", err);
    });
  })();
}