// Login page effects: matrix rain, typewriter boot, shake on error, caps-lock warning.
// Imported by app.js. All DOM built with createElement and textContent — CWE-79 safe.

// ── 1. MATRIX RAIN ───────────────────────────────────────────────────────────
const CHARS = "アイウエオカキクケコサシスセソタチツテトナニヌネノ01";

export function startMatrixRain(container) {
  const canvas = document.createElement("canvas");
  canvas.className = "matrix-canvas";
  container.prepend(canvas);
  const ctx = canvas.getContext("2d");
  let cols, drops, raf;

  function resize() {
    canvas.width  = container.offsetWidth;
    canvas.height = container.offsetHeight;
    cols  = Math.floor(canvas.width / 16);
    drops = Array.from({ length: cols }, () => Math.random() * -50);
  }

  function draw() {
    // semi-transparent fade gives the trail effect
    ctx.fillStyle = "rgba(0,0,0,.08)";
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    ctx.fillStyle = "#00ff88";
    ctx.font = "13px 'Share Tech Mono', monospace";
    for (let i = 0; i < cols; i++) {
      const char = CHARS[Math.floor(Math.random() * CHARS.length)];
      ctx.fillText(char, i * 16, drops[i] * 16);
      if (drops[i] * 16 > canvas.height && Math.random() > 0.975) drops[i] = 0;
      drops[i] += 0.5;
    }
    raf = requestAnimationFrame(draw);
  }

  const obs = new ResizeObserver(resize);
  obs.observe(container);
  resize();
  draw();

  // respect prefers-reduced-motion
  if (matchMedia("(prefers-reduced-motion: reduce)").matches) {
    cancelAnimationFrame(raf);
    ctx.clearRect(0, 0, canvas.width, canvas.height);
  }

  return () => { cancelAnimationFrame(raf); obs.disconnect(); canvas.remove(); };
}

// ── 12. TYPEWRITER BOOT SEQUENCE ─────────────────────────────────────────────
const BOOT_LINES = [
  "> LOGINGUARDIAN v1.1.0",
  "> LOADING THREAT MODULES...",
  "> INITIALISING RISK ENGINE...",
  "> SECURE CHANNEL ESTABLISHED.",
  "> READY.",
];

export function runBootSequence(container, onDone) {
  const pre = document.createElement("pre");
  pre.className = "boot-seq";
  container.append(pre);

  let lineIdx = 0, charIdx = 0;

  function typeNext() {
    if (lineIdx >= BOOT_LINES.length) {
      setTimeout(() => {
        pre.classList.add("boot-fade");
        setTimeout(() => { pre.remove(); onDone(); }, 350);
      }, 300);
      return;
    }
    const line = BOOT_LINES[lineIdx];
    if (charIdx < line.length) {
      pre.textContent += line[charIdx++];
      setTimeout(typeNext, 28);
    } else {
      pre.textContent += "\n";
      lineIdx++; charIdx = 0;
      setTimeout(typeNext, lineIdx === BOOT_LINES.length ? 0 : 90);
    }
  }

  // skip animation for reduced-motion users
  if (matchMedia("(prefers-reduced-motion: reduce)").matches) {
    onDone();
    return;
  }
  typeNext();
}

// ── 13. SHAKE ANIMATION ON FAILED LOGIN ──────────────────────────────────────
export function shakeForm(form) {
  if (matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  form.classList.remove("shake");
  void form.offsetWidth; // force reflow to restart animation
  form.classList.add("shake");
}

// ── 14. CAPS LOCK WARNING ─────────────────────────────────────────────────────
export function initCapsLockWarning(passwordInput) {
  const warn = document.createElement("p");
  warn.className = "caps-warn";
  warn.setAttribute("role", "alert");
  warn.textContent = "⚠ CAPS LOCK ON";
  warn.hidden = true;
  passwordInput.parentNode.insertBefore(warn, passwordInput.nextSibling);

  const check = (e) => {
    if (e.getModifierState) warn.hidden = !e.getModifierState("CapsLock");
  };
  passwordInput.addEventListener("keyup",   check);
  passwordInput.addEventListener("keydown", check);
}
