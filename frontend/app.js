// ═══════════════════════════════════════════════════════════════
// EncuestAPI — Frontend Application
// Capa 1: Landing con carousel showcase + GSAP animations
// Capa 2: Dashboard con pipeline, encuestas, estadísticas y DLQ
// ═══════════════════════════════════════════════════════════════

"use strict";

// ═══════════════════════════════════════════════════════════════
// CONFIG
// ═══════════════════════════════════════════════════════════════

const API_BASE = "https://encuesta-lbow.onrender.com";

const DEPARTAMENTOS = [
  "Antioquia", "Cundinamarca", "Valle del Cauca", "Atlántico",
  "Bolívar", "Santander", "Nariño", "Boyacá", "Cauca", "Córdoba",
  "Magdalena", "Tolima", "Huila", "Cesar", "Meta", "Risaralda",
  "Caldas", "Norte de Santander", "Sucre", "Quindío"
];

const ESTRATO_COLORS = {
  1: "#94A3B8", 2: "#64748B", 3: "#2563EB",
  4: "#1D4ED8", 5: "#F97316", 6: "#EA580C"
};

const DEPT_COLORS = ["#2563EB", "#3B82F6", "#1D4ED8", "#60A5FA", "#93C5FD"];

// ═══════════════════════════════════════════════════════════════
// STATE
// ═══════════════════════════════════════════════════════════════

const state = {
  stats: null, records: [], dlq: [],
  currentPanel: "pipeline",
  accepted: 0, rejected: 0,
  lastRefresh: null, refreshInterval: null, refreshTimer: null,
};

// ═══════════════════════════════════════════════════════════════
// UTILIDADES
// ═══════════════════════════════════════════════════════════════

function showApiBanner() { document.getElementById("api-banner").classList.remove("hidden"); }
function hideApiBanner() { document.getElementById("api-banner").classList.add("hidden"); }

async function apiFetch(url, opts = {}) {
  try {
    const res = await fetch(url, opts);
    hideApiBanner();
    return res;
  } catch (err) {
    showApiBanner();
    throw err;
  }
}

// ═══════════════════════════════════════════════════════════════
// API LAYER
// ═══════════════════════════════════════════════════════════════

async function fetchStats() {
  const res = await apiFetch(`${API_BASE}/encuestas/estadisticas/`);
  const data = await res.json();
  state.stats = data;
  state.lastRefresh = Date.now();
  return data;
}

async function fetchRecords() {
  const res = await apiFetch(`${API_BASE}/encuestas/`);
  const data = await res.json();
  state.records = data;
  return data;
}

async function fetchDLQ() {
  const res = await apiFetch(`${API_BASE}/errores/`);
  const data = await res.json();
  state.dlq = data;
  return data;
}

async function submitSurvey(payload) {
  const res = await apiFetch(`${API_BASE}/ingesta/`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return { status: res.status, body: await res.json() };
}

async function deleteRecord(id) {
  const res = await apiFetch(`${API_BASE}/encuestas/${id}`, { method: "DELETE" });
  return res.status === 204;
}

async function deleteError(index) {
  const res = await apiFetch(`${API_BASE}/errores/${index}`, { method: "DELETE" });
  return res.status === 204;
}

async function exportCSV() {
  try {
    const res = await apiFetch(`${API_BASE}/encuestas/exportar/`);
    const csvText = await res.text();
    const blob = new Blob([csvText], { type: "text/csv" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url; a.download = "encuestas.csv"; a.click();
    URL.revokeObjectURL(url);
  } catch (err) { console.error("Error al exportar CSV:", err); }
}

// ═══════════════════════════════════════════════════════════════
// CAROUSEL
// ═══════════════════════════════════════════════════════════════

let carouselIndex = 0;
let carouselInterval = null;
const CAROUSEL_DELAY = 4000;

function goToSlide(index) {
  const track = document.getElementById("carousel-track");
  if (!track) return;
  const slides = track.querySelectorAll(".carousel-slide");
  const total = slides.length;
  if (index < 0) index = total - 1;
  if (index >= total) index = 0;
  carouselIndex = index;
  track.style.transform = `translateX(-${index * 100}%)`;
  slides.forEach((s, i) => s.classList.toggle("slide-active", i === index));
  document.querySelectorAll(".carousel-dot").forEach((d, i) => d.classList.toggle("active", i === index));
}

function nextSlide() { goToSlide(carouselIndex + 1); }
function prevSlide() { goToSlide(carouselIndex - 1); }
function startCarousel() { stopCarousel(); carouselInterval = setInterval(nextSlide, CAROUSEL_DELAY); }
function stopCarousel() { if (carouselInterval) clearInterval(carouselInterval); carouselInterval = null; }

function initCarousel() {
  const wrapper = document.querySelector(".carousel-wrapper");
  if (!wrapper) return;
  document.getElementById("carousel-prev")?.addEventListener("click", () => { prevSlide(); startCarousel(); });
  document.getElementById("carousel-next")?.addEventListener("click", () => { nextSlide(); startCarousel(); });
  document.querySelectorAll(".carousel-dot").forEach(dot => {
    dot.addEventListener("click", () => { goToSlide(+dot.dataset.slide); startCarousel(); });
  });
  wrapper.addEventListener("mouseenter", stopCarousel);
  wrapper.addEventListener("mouseleave", startCarousel);
  document.addEventListener("keydown", e => {
    if (document.getElementById("landing").classList.contains("hidden")) return;
    if (e.key === "ArrowLeft") { prevSlide(); startCarousel(); }
    if (e.key === "ArrowRight") { nextSlide(); startCarousel(); }
  });
  startCarousel();
}

// ═══════════════════════════════════════════════════════════════
// GSAP — Landing Animations
// ═══════════════════════════════════════════════════════════════

/**
 * Split headline text into <span class="word"> wrappers for GSAP stagger.
 * Uses TreeWalker to only wrap text node words, leaving .dot spans intact.
 */
function splitHeadlineWords() {
  const headline = document.querySelector(".hero-headline");
  if (!headline) return;

  // Collect text nodes that are direct children (not inside .dot spans)
  const walker = document.createTreeWalker(headline, NodeFilter.SHOW_TEXT, {
    acceptNode(node) {
      // Skip if inside a .dot span or .rotating-word span
      if (node.parentElement.classList.contains("dot") ||
          node.parentElement.classList.contains("rotating-word") ||
          node.parentElement.classList.contains("rotating-word-container")) {
        return NodeFilter.FILTER_REJECT;
      }
      return node.textContent.trim() ? NodeFilter.FILTER_ACCEPT : NodeFilter.FILTER_SKIP;
    }
  });

  const textNodes = [];
  while (walker.nextNode()) textNodes.push(walker.currentNode);

  textNodes.forEach(node => {
    const frag = document.createDocumentFragment();
    node.textContent.split(/(\s+)/g).forEach(part => {
      if (/^\s+$/.test(part)) {
        frag.appendChild(document.createTextNode(part));
      } else if (part) {
        const span = document.createElement("span");
        span.className = "word";
        span.style.display = "inline-block";
        span.textContent = part;
        frag.appendChild(span);
      }
    });
    node.parentNode.replaceChild(frag, node);
  });
}

/**
 * Cinematic entrance sequence using GSAP timeline.
 * Uses onComplete callbacks to ensure elements are always visible after animation.
 */
function initLandingAnimations() {
  if (typeof gsap === "undefined") return;
  gsap.registerPlugin(ScrollTrigger);

  // Ensure headline elements are visible initially (fallback safety)
  gsap.set([".hero-headline", ".hero-subtitle", ".btn-cta", ".navbar", ".carousel-wrapper"], {
    visibility: "visible"
  });

  const words = document.querySelectorAll(".hero-headline .word");
  const dots = document.querySelectorAll(".hero-headline .dot");

  const tl = gsap.timeline({
    defaults: { ease: "power3.out" },
    onComplete: () => {
      // Final safety: clear all transforms to ensure nothing stays hidden
      gsap.set([".navbar", ".hero-subtitle", ".btn-cta", ".carousel-wrapper", ".glow-orb"], {
        clearProps: "all"
      });
      if (words.length) gsap.set(words, { clearProps: "all" });
      if (dots.length) gsap.set(dots, { clearProps: "all" });
    }
  });

  // 1. Navbar slides down
  tl.from(".navbar", { y: -80, opacity: 0, duration: 0.8 });

  // 2. Headline words reveal with stagger
  if (words.length) {
    tl.from(words, {
      y: 60, opacity: 0, rotateX: -15,
      stagger: 0.08, duration: 0.7,
    }, "-=0.3");
  }

  // 3. Orange dots pop in with bounce
  if (dots.length) {
    tl.from(dots, {
      scale: 0, opacity: 0, duration: 0.4,
      ease: "back.out(3)", stagger: 0.1,
    }, "-=0.3");
  }

  // 4. Subtitle slides in from left
  tl.from(".hero-subtitle", { x: -30, opacity: 0, duration: 0.6 }, "-=0.2");

  // 5. CTA button rises up
  tl.from(".btn-cta", { y: 20, opacity: 0, duration: 0.5 }, "-=0.2");

  // 6. Carousel container scales in
  tl.from(".carousel-wrapper", {
    scale: 0.92, opacity: 0, duration: 0.8, ease: "power2.out",
  }, "-=0.5");

  // 7. Glow orbs fade in last
  tl.from(".glow-orb", {
    opacity: 0, scale: 0.5, stagger: 0.15, duration: 1,
  }, "-=0.6");

  // 8. Start rotating words after entrance completes
  tl.call(() => initRotatingWords());
}

/**
 * Magnetic CTA button — follows cursor slightly.
 */
function initMagneticCTA() {
  if (typeof gsap === "undefined") return;
  const ctaBtn = document.getElementById("cta-button");
  if (!ctaBtn) return;

  ctaBtn.addEventListener("mousemove", (e) => {
    const rect = ctaBtn.getBoundingClientRect();
    const dx = (e.clientX - rect.left - rect.width / 2) * 0.15;
    const dy = (e.clientY - rect.top - rect.height / 2) * 0.15;
    gsap.to(ctaBtn, { x: dx, y: dy, duration: 0.3, ease: "power2.out" });
  });
  ctaBtn.addEventListener("mouseleave", () => {
    gsap.to(ctaBtn, { x: 0, y: 0, duration: 0.5, ease: "elastic.out(1, 0.5)" });
  });
}

/**
 * Parallax on carousel wrapper — subtle movement with mouse.
 */
function initCarouselParallax() {
  if (typeof gsap === "undefined") return;
  const hero = document.querySelector(".hero");
  if (!hero) return;

  hero.addEventListener("mousemove", (e) => {
    const x = (e.clientX / window.innerWidth - 0.5) * 15;
    const y = (e.clientY / window.innerHeight - 0.5) * 10;
    gsap.to(".carousel-wrapper", { x, y, duration: 0.8, ease: "power2.out" });
  });
}

/**
 * Glow orbs drift slowly with infinite GSAP tweens.
 */
function initGlowOrbDrift() {
  if (typeof gsap === "undefined") return;
  document.querySelectorAll(".glow-orb").forEach((orb, i) => {
    gsap.to(orb, {
      x: "random(-30, 30)",
      y: "random(-20, 20)",
      duration: "random(4, 7)",
      repeat: -1,
      yoyo: true,
      ease: "sine.inOut",
      delay: i * 0.5,
    });
  });
}

/**
 * Navbar scroll listener — adds .scrolled class.
 */
function initNavbarScroll() {
  const navbar = document.querySelector(".navbar");
  if (!navbar) return;
  window.addEventListener("scroll", () => {
    navbar.classList.toggle("scrolled", window.scrollY > 40);
  }, { passive: true });
}

/**
 * Rotating word effect — cycles through gradient-colored words.
 */
function initRotatingWords() {
  const words = document.querySelectorAll(".rotating-word");
  if (words.length === 0) return;

  let currentIndex = 0;
  const DISPLAY_TIME = 2500;
  const TRANSITION_TIME = 500;

  setInterval(() => {
    const current = words[currentIndex];
    const nextIndex = (currentIndex + 1) % words.length;
    const next = words[nextIndex];

    // Fade out current
    current.classList.remove("active", "fade-in");
    current.classList.add("fade-out");

    setTimeout(() => {
      current.classList.remove("fade-out");
      current.style.position = "absolute";

      next.classList.remove("fade-out");
      next.classList.add("active", "fade-in");
      next.style.position = "relative";

      currentIndex = nextIndex;
    }, TRANSITION_TIME + 100);
  }, DISPLAY_TIME + TRANSITION_TIME * 2 + 100);
}

// ═══════════════════════════════════════════════════════════════
// NAVIGATION — Landing ↔ Dashboard + Sidebar
// ═══════════════════════════════════════════════════════════════

function showDashboard() {
  if (typeof gsap !== "undefined") {
    // GSAP-powered exit animation
    const tl = gsap.timeline({
      onComplete: () => {
        document.getElementById("landing").classList.add("hidden");
        document.getElementById("dashboard").classList.remove("hidden");
        gsap.from(".sidebar", { x: -240, duration: 0.5, ease: "power3.out" });
        gsap.from(".dash-main", { opacity: 0, x: 30, duration: 0.6, ease: "power2.out", delay: 0.2 });
        stopCarousel();
        showPanel("pipeline");
        updateSidebarStatus();
        updateThermometer();
      }
    });
    tl.to(".carousel-wrapper", { scale: 0.95, opacity: 0, duration: 0.4 })
      .to(".hero-right", { x: 40, opacity: 0, duration: 0.3 }, "-=0.3")
      .to(".navbar", { y: -60, opacity: 0, duration: 0.3 }, "-=0.2");
  } else {
    // Fallback without GSAP
    document.getElementById("landing").classList.add("hidden");
    document.getElementById("dashboard").classList.remove("hidden");
    stopCarousel();
    showPanel("pipeline");
    updateSidebarStatus();
    updateThermometer();
  }
}

function showLanding() {
  document.getElementById("dashboard").classList.add("hidden");
  document.getElementById("landing").classList.remove("hidden");

  // Reset GSAP transforms on landing elements
  if (typeof gsap !== "undefined") {
    gsap.set([".carousel-wrapper", ".hero-right", ".navbar"], {
      clearProps: "all"
    });
  }
  startCarousel();
}

function showPanel(name) {
  state.currentPanel = name;
  document.querySelectorAll(".panel").forEach(p => p.classList.remove("active"));
  const panel = document.getElementById(`panel-${name}`);
  if (panel) panel.classList.add("active");

  document.querySelectorAll(".sidebar-link[data-panel]").forEach(link => {
    link.classList.toggle("active", link.dataset.panel === name);
  });

  if (name === "encuestas") loadEncuestas();
  if (name === "estadisticas") loadEstadisticas();
  if (name === "dlq") loadDLQ();
}

// ═══════════════════════════════════════════════════════════════
// SIDEBAR STATUS
// ═══════════════════════════════════════════════════════════════

async function updateSidebarStatus() {
  const el = document.getElementById("sidebar-status");
  if (!el) return;
  try {
    await apiFetch(`${API_BASE}/`);
    el.innerHTML = `<span class="status-dot status-online"></span><span class="status-text">API conectada</span>`;
  } catch {
    el.innerHTML = `<span class="status-dot status-offline"></span><span class="status-text">API desconectada</span>`;
  }
}

// ═══════════════════════════════════════════════════════════════
// THERMOMETER
// ═══════════════════════════════════════════════════════════════

function updateThermometer() {
  const total = state.accepted + state.rejected;
  const accPct = total > 0 ? (state.accepted / total * 100) : 100;
  const rejPct = total > 0 ? (state.rejected / total * 100) : 0;
  document.getElementById("thermo-accepted").style.width = accPct + "%";
  document.getElementById("thermo-rejected").style.width = rejPct + "%";
  document.getElementById("thermo-label-acc").textContent = `✓ Aceptados: ${state.accepted}`;
  document.getElementById("thermo-label-rej").textContent = `✗ Rechazados: ${state.rejected}`;
}

// ═══════════════════════════════════════════════════════════════
// FORM — Collect Survey Data
// ═══════════════════════════════════════════════════════════════

function collectFormData() {
  const nombre = document.getElementById("inp-nombre").value.trim();
  const edad = parseInt(document.getElementById("inp-edad").value, 10);
  const estrato = parseInt(document.getElementById("inp-estrato").value, 10);
  const departamento = document.getElementById("inp-departamento").value;

  const inputs = document.querySelectorAll(".question-input");
  const respuestas = Array.from(inputs).map((input) => {
    const preguntaId = parseInt(input.dataset.preguntaId, 10);
    const tipo = input.dataset.tipo;
    let respuesta;

    if (tipo === "likert") {
      respuesta = parseInt(input.value, 10);
    } else if (tipo === "porcentaje") {
      respuesta = parseFloat(input.value);
    } else {
      respuesta = input.value.trim();
    }

    return { pregunta_id: preguntaId, tipo, respuesta };
  });

  return {
    encuestado: { id: Date.now() % 10000, nombre, edad, estrato, departamento },
    respuestas,
  };
}

// ═══════════════════════════════════════════════════════════════
// PIPELINE ANIMATION
// ═══════════════════════════════════════════════════════════════

function resetPipelineStages() {
  const anim = document.getElementById("pipeline-anim");
  anim.classList.remove("visible");
  document.querySelectorAll(".stage").forEach(s => { s.className = "stage"; });
}

async function animatePipelineStages(status) {
  const stageIds = ["stage-ingesta", "stage-validacion", "stage-limpieza", "stage-almacenamiento"];
  const anim = document.getElementById("pipeline-anim");
  anim.classList.add("visible");

  for (let i = 0; i < stageIds.length; i++) {
    const stage = document.getElementById(stageIds[i]);
    stage.classList.add("active");
    await new Promise(r => setTimeout(r, 500));
    stage.classList.remove("active");

    if (status === "rejected" && i === 1) {
      stage.classList.add("failed");
      return;
    }
    stage.classList.add("done");
  }
}

// ═══════════════════════════════════════════════════════════════
// FORM SUBMISSION
// ═══════════════════════════════════════════════════════════════

async function handleSubmit(e) {
  e.preventDefault();
  const btn = document.getElementById("btn-submit");
  const resultEl = document.getElementById("submit-result");
  resultEl.classList.add("hidden");
  resultEl.innerHTML = "";

  btn.disabled = true;
  btn.textContent = "Procesando…";
  resetPipelineStages();

  try {
    const payload = collectFormData();
    const { status, body } = await submitSurvey(payload);

    if (status === 201) {
      state.accepted++;
      await animatePipelineStages("accepted");
      resultEl.className = "submit-result result-accepted";
      const rec = body;
      resultEl.innerHTML = `
        <button class="result-close" onclick="this.parentElement.classList.add('hidden')">×</button>
        <div class="result-title" style="color:#16A34A">✓ Encuesta Aceptada</div>
        <div class="result-detail">
          <code>#${rec._ingestion_id || rec.encuestado?.id}</code><br>
          Nombre: <strong>${rec.encuestado?.nombre || ''}</strong><br>
          Ingresada el: <code>${rec._ingested_at || new Date().toISOString()}</code>
        </div>`;
      resultEl.classList.remove("hidden");
      document.getElementById("survey-form").reset();
      setTimeout(() => resultEl.classList.add("hidden"), 8000);
    } else {
      state.rejected++;
      await animatePipelineStages("rejected");
      resultEl.className = "submit-result result-rejected";
      const errors = body.detail || [];
      const errorHTML = Array.isArray(errors)
        ? errors.map(err => {
            const loc = Array.isArray(err.loc) ? err.loc.join(" → ") : "campo";
            return `<div class="error-item"><span class="error-campo">${loc}</span>${err.msg || err}</div>`;
          }).join("")
        : `<div class="error-item">${JSON.stringify(errors)}</div>`;
      resultEl.innerHTML = `
        <button class="result-close" onclick="this.parentElement.classList.add('hidden')">×</button>
        <div class="result-title" style="color:var(--accent-dark)">✗ Encuesta Rechazada</div>
        ${errorHTML}`;
      resultEl.classList.remove("hidden");
    }
    updateThermometer();
  } catch (err) {
    console.error("Submit error:", err);
  } finally {
    btn.disabled = false;
    btn.textContent = "Enviar al Pipeline →";
  }
}

// ═══════════════════════════════════════════════════════════════
// COUNT-UP ANIMATION
// ═══════════════════════════════════════════════════════════════

function animateCountUp(el, target, duration = 1000) {
  const start = performance.now();
  const isFloat = target !== Math.floor(target);
  function tick(now) {
    const progress = Math.min((now - start) / duration, 1);
    const val = progress * target;
    el.textContent = isFloat ? val.toFixed(1) : Math.round(val);
    if (progress < 1) requestAnimationFrame(tick);
  }
  requestAnimationFrame(tick);
}

// ═══════════════════════════════════════════════════════════════
// PANEL: ENCUESTAS
// ═══════════════════════════════════════════════════════════════

async function loadEncuestas() {
  const container = document.getElementById("encuestas-content");
  try {
    const records = await fetchRecords();
    if (!records.length) {
      container.innerHTML = `
        <div class="empty-state">
          <div class="empty-state-icon">📋</div>
          <div class="empty-state-title">Sin encuestas validadas</div>
          <div class="empty-state-text">Las encuestas aceptadas por el pipeline aparecerán aquí.</div>
          <button class="empty-state-btn" onclick="showPanel('pipeline')">Ir al Pipeline →</button>
        </div>`;
      return;
    }
    let html = `<table class="data-table"><thead><tr>
      <th>ID</th><th>Nombre</th><th>Edad</th><th>Estrato</th>
      <th>Departamento</th><th>Respuestas</th><th>Acciones</th>
    </tr></thead><tbody>`;
    records.forEach(rec => {
      const enc = rec.encuestado || {};
      const id = enc.id ?? rec._ingestion_id ?? "—";
      const st = enc.estrato ?? 0;
      const stClass = st <= 2 ? "e-low" : st <= 4 ? "e-mid" : "e-high";
      const respLen = (rec.respuestas || []).length;
      html += `<tr id="row-${id}">
        <td><span class="id-badge">#${id}</span></td>
        <td>${enc.nombre || "—"}</td>
        <td>${enc.edad ?? "—"}</td>
        <td><span class="estrato-badge ${stClass}">${st}</span></td>
        <td>${enc.departamento || "—"}</td>
        <td>${respLen}</td>
        <td>
          <button class="btn-table btn-view" onclick='viewRecord(${JSON.stringify(rec).replace(/'/g,"&#39;")})'>Ver</button>
          <button class="btn-table btn-delete" onclick="confirmDeleteRecord(${id})">Eliminar</button>
        </td>
      </tr>`;
    });
    html += `</tbody></table>`;
    if (records.length > 10) html += `<div class="table-count">Mostrando ${records.length} de ${records.length} registros</div>`;
    container.innerHTML = html;
  } catch (err) { container.innerHTML = `<p>Error al cargar encuestas.</p>`; }
}

function viewRecord(rec) {
  const modal = document.getElementById("record-modal");
  const name = rec.encuestado?.nombre || "Encuesta";
  const id = rec.encuestado?.id || rec._ingestion_id || "";
  document.getElementById("modal-title").textContent = `Encuesta #${id} — ${name}`;
  const json = JSON.stringify(rec, null, 2);
  const highlighted = json
    .replace(/"([^"]+)":/g, '<span class="json-key">"$1"</span>:')
    .replace(/: "(.*?)"/g, ': <span class="json-string">"$1"</span>')
    .replace(/: (\d+\.?\d*)/g, ': <span class="json-number">$1</span>');
  document.getElementById("modal-body").innerHTML = `<pre>${highlighted}</pre>`;
  modal.classList.remove("hidden");
}

async function confirmDeleteRecord(id) {
  if (!confirm(`¿Eliminar la encuesta #${id}?`)) return;
  try {
    await deleteRecord(id);
    const row = document.getElementById(`row-${id}`);
    if (row) { row.style.transition = "opacity 0.3s"; row.style.opacity = 0; setTimeout(() => row.remove(), 300); }
    else loadEncuestas();
  } catch (err) { alert("Error al eliminar."); }
}

// ═══════════════════════════════════════════════════════════════
// PANEL: ESTADÍSTICAS
// ═══════════════════════════════════════════════════════════════

async function loadEstadisticas() {
  const container = document.getElementById("stats-content");
  try {
    const s = await fetchStats();
    const total = s.total_encuestas || 0;
    const rej = s.total_rechazados || 0;
    const avgAge = s.promedio_edad;
    const tasa = total + rej > 0 ? Math.round(total / (total + rej) * 100) : 100;
    const tasaColor = tasa >= 80 ? "mc-green" : "mc-orange";

    let html = `<div class="stats-metrics">
      <div class="metric-card mc-blue"><div class="metric-label">Total Encuestas</div><div class="metric-value" id="mv-total">0</div></div>
      <div class="metric-card mc-blue"><div class="metric-label">Promedio de Edad</div><div class="metric-value" id="mv-age">${avgAge != null ? "0" : "—"}</div></div>
      <div class="metric-card mc-orange"><div class="metric-label">Total Rechazados</div><div class="metric-value" id="mv-rej">0</div></div>
      <div class="metric-card ${tasaColor}"><div class="metric-label">Tasa de Aceptación</div><div class="metric-value" id="mv-tasa">0%</div></div>
    </div>`;

    html += `<div class="stats-charts">`;

    const ed = s.distribucion_estrato || {};
    const maxEstrato = Math.max(...Object.values(ed), 1);
    html += `<div class="chart-card"><div class="chart-title">Estrato Socioeconómico</div>`;
    for (let i = 1; i <= 6; i++) {
      const val = ed[i] || 0;
      const pct = (val / maxEstrato * 100).toFixed(1);
      const color = ESTRATO_COLORS[i] || "#2563EB";
      html += `<div class="hbar-row"><span class="hbar-label">Estrato ${i}</span><div class="hbar-track"><div class="hbar-fill" style="width:0%;background:${color}" data-width="${pct}%"></div></div><span class="hbar-count">${val}</span></div>`;
    }
    html += `</div>`;

    const dd = s.distribucion_departamento || {};
    const sorted = Object.entries(dd).sort((a, b) => b[1] - a[1]).slice(0, 5);
    const maxDept = sorted.length > 0 ? sorted[0][1] : 1;
    html += `<div class="chart-card"><div class="chart-title">Distribución Geográfica</div>`;
    sorted.forEach(([name, val], i) => {
      const pct = (val / maxDept * 100).toFixed(1);
      const color = DEPT_COLORS[i] || "#2563EB";
      html += `<div class="hbar-row"><span class="hbar-label">${name}</span><div class="hbar-track"><div class="hbar-fill" style="width:0%;background:${color}" data-width="${pct}%"></div></div><span class="hbar-count">${val}</span></div>`;
    });
    if (!sorted.length) html += `<p style="color:var(--gray-400);font-size:13px">Sin datos de departamentos.</p>`;
    html += `</div></div>`;

    container.innerHTML = html;

    requestAnimationFrame(() => {
      animateCountUp(document.getElementById("mv-total"), total);
      if (avgAge != null) animateCountUp(document.getElementById("mv-age"), avgAge);
      animateCountUp(document.getElementById("mv-rej"), rej);
      const tasaEl = document.getElementById("mv-tasa");
      const start = performance.now();
      function tickTasa(now) {
        const p = Math.min((now - start) / 1000, 1);
        tasaEl.textContent = Math.round(p * tasa) + "%";
        if (p < 1) requestAnimationFrame(tickTasa);
      }
      requestAnimationFrame(tickTasa);
      setTimeout(() => {
        document.querySelectorAll(".hbar-fill[data-width]").forEach(bar => {
          bar.style.width = bar.dataset.width;
        });
      }, 100);
    });
  } catch (err) { container.innerHTML = `<p>Error al cargar estadísticas.</p>`; }
}

// ═══════════════════════════════════════════════════════════════
// PANEL: DLQ
// ═══════════════════════════════════════════════════════════════

async function loadDLQ() {
  const container = document.getElementById("dlq-content");
  const badge = document.getElementById("dlq-count-badge");
  try {
    const dlq = await fetchDLQ();
    badge.textContent = dlq.length;

    if (!dlq.length) {
      container.innerHTML = `
        <div class="dlq-clean">
          <div class="dlq-clean-icon">🛡️</div>
          <div class="dlq-clean-title">Pipeline limpio</div>
          <div class="dlq-clean-text">Todos los registros han pasado la validación correctamente.</div>
        </div>`;
      return;
    }

    let html = "";
    dlq.forEach((rec, i) => {
      const ts = rec.rejected_at || "—";
      const errors = rec.errors || [];
      const errorPills = errors.map(err => {
        return `<span class="dlq-error-pill"><code>error</code> ${err}</span>`;
      }).join("");
      html += `
        <div class="dlq-card" id="dlq-card-${i}">
          <div class="dlq-header">
            <div><span class="dlq-badge">RECHAZADO</span><span class="dlq-index">#${i}</span></div>
            <span class="dlq-timestamp">${ts}</span>
          </div>
          <div class="dlq-body">${errorPills || '<span style="color:var(--gray-400)">Sin detalles</span>'}</div>
          <div class="dlq-footer">
            <button class="btn-dlq-delete" onclick="confirmDeleteDLQ(${i})">Eliminar expediente</button>
          </div>
        </div>`;
    });
    container.innerHTML = html;
  } catch (err) { container.innerHTML = `<p>Error al cargar DLQ.</p>`; }
}

async function confirmDeleteDLQ(index) {
  if (!confirm(`¿Eliminar el expediente #${index} del DLQ?`)) return;
  try {
    await deleteError(index);
    const card = document.getElementById(`dlq-card-${index}`);
    if (card) {
      card.classList.add("removing");
      setTimeout(() => loadDLQ(), 400);
    } else loadDLQ();
  } catch (err) { alert("Error al eliminar."); }
}

// ═══════════════════════════════════════════════════════════════
// REFRESH INDICATOR
// ═══════════════════════════════════════════════════════════════

function startRefreshTimer() {
  if (state.refreshTimer) clearInterval(state.refreshTimer);
  state.refreshTimer = setInterval(() => {
    const el = document.getElementById("refresh-indicator");
    if (!el || !state.lastRefresh) return;
    const secs = Math.round((Date.now() - state.lastRefresh) / 1000);
    el.textContent = `Última actualización: hace ${secs} segundos`;
  }, 1000);

  if (state.refreshInterval) clearInterval(state.refreshInterval);
  state.refreshInterval = setInterval(() => {
    if (state.currentPanel === "estadisticas") loadEstadisticas();
  }, 30000);
}

/**
 * Configura el botón de prueba de rechazo.
 * Envía un payload inválido predefinido para demostrar
 * el flujo de rechazo del pipeline en presentaciones.
 */
function setupTestRejectButton() {
  const btn = document.getElementById('btn-test-reject');
  if (!btn) return;

  const INVALID_PAYLOAD = {
    encuestado: {
      nombre: "",
      edad: 200,
      estrato: 9,
      departamento: "Bogota"
    },
    respuestas: []
  };

  btn.addEventListener('click', async () => {
    btn.disabled = true;
    btn.innerHTML = `
      <svg width="14" height="14" viewBox="0 0 24 24"
        fill="none" stroke="currentColor" stroke-width="2.5"
        stroke-linecap="round" stroke-linejoin="round"
        style="animation: spin 1s linear infinite">
        <path d="M21 12a9 9 0 11-6.219-8.56"/>
      </svg>
      Enviando payload inválido...
    `;

    const resultEl = document.getElementById('submit-result');
    resultEl.classList.add('hidden');
    resultEl.innerHTML = '';
    resetPipelineStages();

    try {
      const { status, body } = await submitSurvey(INVALID_PAYLOAD);

      if (status === 201) {
        state.accepted++;
        await animatePipelineStages('accepted');
      } else {
        state.rejected++;
        await animatePipelineStages('rejected');
        resultEl.className = 'submit-result result-rejected';
        const errors = body.detail || body.errores || [];
        const errorHTML = Array.isArray(errors)
          ? errors.map(err => {
              const loc = err.loc ? err.loc.join(' → ') : (err.campo || 'campo');
              return `<div class="error-item"><span class="error-campo">${loc}</span>${err.msg || err.mensaje || err}</div>`;
            }).join('')
          : `<div class="error-item">${JSON.stringify(errors)}</div>`;
        resultEl.innerHTML = `
          <button class="result-close" onclick="this.parentElement.classList.add('hidden')">×</button>
          <div class="result-title" style="color:var(--accent-dark)">✗ Rechazo de Prueba</div>
          ${errorHTML}`;
        resultEl.classList.remove('hidden');
      }
      updateThermometer();
      await Promise.all([fetchDLQ(), fetchStats()]);
    } catch (err) {
      console.error('[TEST REJECT] Error:', err);
    } finally {
      btn.disabled = false;
      btn.innerHTML = `
        <svg width="14" height="14" viewBox="0 0 24 24"
          fill="none" stroke="currentColor" stroke-width="2.5"
          stroke-linecap="round" stroke-linejoin="round">
          <path d="M9 3H5a2 2 0 00-2 2v4m6-6h10a2 2 0
            012 2v4M9 3v18m0 0h10a2 2 0 002-2V9M9
            21H5a2 2 0 01-2-2V9m0 0h18"/>
        </svg>
        Probar rechazo del pipeline
      `;
    }
  });
}

// ═══════════════════════════════════════════════════════════════
// INIT
// ═══════════════════════════════════════════════════════════════

function populateDepartamentos() {
  const sel = document.getElementById("inp-departamento");
  if (!sel) return;
  DEPARTAMENTOS.forEach(d => {
    const opt = document.createElement("option");
    opt.value = d; opt.textContent = d;
    sel.appendChild(opt);
  });
}

document.addEventListener("DOMContentLoaded", () => {
  // ── LANDING ANIMATIONS ──
  splitHeadlineWords();
  initLandingAnimations();
  initMagneticCTA();
  initCarouselParallax();
  initGlowOrbDrift();
  initNavbarScroll();

  // ── CAROUSEL ──
  initCarousel();

  // ── NAVIGATION ──
  document.getElementById("cta-button")?.addEventListener("click", showDashboard);
  document.getElementById("nav-dashboard-link")?.addEventListener("click", e => { e.preventDefault(); showDashboard(); });
  document.getElementById("back-to-landing")?.addEventListener("click", e => { e.preventDefault(); showLanding(); });

  // Sidebar navigation
  document.querySelectorAll(".sidebar-link[data-panel]").forEach(link => {
    link.addEventListener("click", e => {
      e.preventDefault();
      showPanel(link.dataset.panel);
    });
  });

  // Quick action cards
  document.getElementById("qc-new-survey")?.addEventListener("click", () => {
    document.getElementById("survey-form")?.scrollIntoView({ behavior: "smooth" });
  });
  document.querySelector("[data-goto='estadisticas']")?.addEventListener("click", () => showPanel("estadisticas"));
  document.getElementById("qc-export")?.addEventListener("click", exportCSV);

  // Form
  populateDepartamentos();
  document.getElementById("survey-form")?.addEventListener("submit", handleSubmit);

  // Refresh buttons
  document.getElementById("btn-refresh-pipeline")?.addEventListener("click", () => updateThermometer());
  document.getElementById("btn-refresh-stats")?.addEventListener("click", loadEstadisticas);

  // CSV export
  document.getElementById("btn-export-csv")?.addEventListener("click", exportCSV);

  // Modal close
  document.getElementById("modal-close")?.addEventListener("click", () => {
    document.getElementById("record-modal").classList.add("hidden");
  });
  document.getElementById("record-modal")?.addEventListener("click", e => {
    if (e.target === e.currentTarget) e.currentTarget.classList.add("hidden");
  });

  // Refresh timer
  startRefreshTimer();

  // Sidebar status ping every 30s
  setInterval(updateSidebarStatus, 30000);

  // API check
  apiFetch(`${API_BASE}/`).then(() => hideApiBanner()).catch(() => showApiBanner());

  // Test reject button
  setupTestRejectButton();
});
