/* Cosmetic entry animation. No requests, credentials, or changes to auth handlers. */
(() => {
  "use strict";
  const gate = document.getElementById("authGate");
  const card = gate?.querySelector(".auth-card");
  const brand = card?.querySelector(".auth-brand");
  if (!gate || !card || !brand) return;
  const reduced = window.matchMedia("(prefers-reduced-motion: reduce)");
  const DURATION = 4220;
  let played = false;
  let active = null;

  function finish(focus = false) {
    if (!active) return;
    const { overlay, timer, wasInert } = active;
    active = null;
    window.clearTimeout(timer);
    overlay.remove();
    gate.classList.remove("dominium-opening-active");
    card.inert = wasInert;
    window.removeEventListener("resize", cancel);
    gate.removeEventListener("scroll", cancel);
    if (focus && !gate.classList.contains("hidden")) {
      const field = gate.querySelector(".auth-form:not(.hidden) input");
      field?.focus({ preventScroll: true });
    }
  }
  function cancel() { finish(); }

  function start() {
    if (played || gate.classList.contains("hidden")) return;
    played = true;
    // Errors, initial administrator setup, and users who prefer reduced motion
    // must be able to use the original login without any delay.
    if (reduced.matches || document.visibilityState === "hidden" ||
      !gate.querySelector("#authMessage")?.classList.contains("hidden") ||
      !gate.querySelector("#authRegisterForm")?.classList.contains("hidden") ||
      card.contains(document.activeElement)) return;
    const rect = card.getBoundingClientRect();
    const logoRect = brand.getBoundingClientRect();
    if (!rect.width || !rect.height || !logoRect.width) return;
    const overlay = document.createElement("div");
    overlay.className = "dominium-auth-opening";
    const shape = document.createElement("div");
    shape.className = "dominium-opening-capsule";
    shape.setAttribute("aria-hidden", "true");
    const identity = document.createElement("div");
    identity.className = "dominium-opening-brand";
    identity.setAttribute("aria-hidden", "true");
    for (const node of [brand.querySelector("img"), brand.querySelector("strong"), brand.querySelector("span")]) {
      if (node) identity.append(node.cloneNode(true));
    }
    for (const [name, value] of Object.entries({
      "--intro-card-x": rect.left + rect.width / 2,
      "--intro-card-y": rect.top + rect.height / 2,
      "--intro-card-w": rect.width,
      "--intro-card-h": rect.height,
      "--intro-brand-x": logoRect.left + logoRect.width / 2,
      "--intro-brand-y": logoRect.top + logoRect.height / 2,
    })) overlay.style.setProperty(name, value + "px");
    const skip = document.createElement("button");
    skip.type = "button";
    skip.className = "dominium-opening-skip";
    skip.textContent = "Pular abertura";
    skip.addEventListener("click", () => finish(true));
    overlay.addEventListener("keydown", event => {
      if (event.key === "Escape") { event.preventDefault(); finish(true); }
    });
    overlay.append(shape, identity, skip);
    const wasInert = card.inert;
    active = { overlay, wasInert, timer: window.setTimeout(finish, DURATION) };
    card.inert = true;
    gate.classList.add("dominium-opening-active");
    gate.append(overlay);
    window.addEventListener("resize", cancel, { once: true });
    gate.addEventListener("scroll", cancel, { passive: true, once: true });
  }

  const observer = new MutationObserver(() => {
    if (gate.classList.contains("hidden") || gate.classList.contains("auth-success") || gate.classList.contains("auth-exit")) {
      finish();
    } else {
      start();
    }
  });
  observer.observe(gate, { attributes: true, attributeFilter: ["class"] });
  reduced.addEventListener?.("change", () => { if (reduced.matches) finish(); });
  document.addEventListener("visibilitychange", () => {
    if (document.visibilityState === "hidden") finish();
  });
  start();
})();
