/* Complaint Shield — Reusable Motion & Micro-Interaction Engine */
(function () {
  const prefersReducedMotion = () =>
    window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  document.documentElement.classList.add("motion-ready");

  /* 1. Scroll-Reveal Observer (plays once) */
  let revealObserver = null;
  function initScrollReveals(scope = document) {
    const els = scope.querySelectorAll(".reveal");
    if (prefersReducedMotion() || typeof IntersectionObserver === "undefined") {
      els.forEach((el) => el.classList.add("in-view"));
      return;
    }

    if (!revealObserver) {
      revealObserver = new IntersectionObserver(
        (entries) => {
          entries.forEach((entry) => {
            if (entry.isIntersecting) {
              entry.target.classList.add("in-view");
              revealObserver.unobserve(entry.target);
            }
          });
        },
        { threshold: 0.12, rootMargin: "0px 0px -24px 0px" }
      );
    }

    els.forEach((el) => {
      if (!el.classList.contains("in-view")) {
        revealObserver.observe(el);
      }
    });
  }

  /* 2. Sliding Active-Tab Pill Indicator */
  function moveNavIndicator(activeBtn) {
    const nav = document.getElementById("mainNav");
    const indicator = document.getElementById("navIndicator");
    if (!nav || !indicator || !activeBtn || nav.style.display === "none") return;

    const btnLeft = activeBtn.offsetLeft;
    const btnWidth = activeBtn.offsetWidth;
    indicator.style.width = `${btnWidth}px`;
    indicator.style.transform = `translateX(${btnLeft}px)`;
    indicator.style.opacity = "1";
  }

  /* 3. Cursor Spotlight + Subtle 3D Hover Tilt */
  function initSpotlights() {
    if (prefersReducedMotion()) return;
    document.querySelectorAll(".spotlight-card").forEach((card) => {
      card.addEventListener("pointermove", (e) => {
        const rect = card.getBoundingClientRect();
        const x = e.clientX - rect.left;
        const y = e.clientY - rect.top;
        card.style.setProperty("--mx", `${x}px`);
        card.style.setProperty("--my", `${y}px`);

        const rx = ((y / rect.height) - 0.5) * -5;
        const ry = ((x / rect.width) - 0.5) * 5;
        card.style.transform = `perspective(700px) rotateX(${rx.toFixed(2)}deg) rotateY(${ry.toFixed(2)}deg) translateY(-2px)`;
      });
      card.addEventListener("pointerleave", () => {
        card.style.transform = "";
      });
    });
  }

  /* 4. Smooth Numeric Count-Up */
  function animateCount(el, targetValue, options = {}) {
    if (!el || typeof targetValue !== "number" || Number.isNaN(targetValue)) return;
    const { decimals = 0, suffix = "", duration = 700 } = options;

    const format = (v) =>
      decimals > 0 ? `${v.toFixed(decimals)}${suffix}` : `${Math.round(v).toLocaleString()}${suffix}`;

    if (prefersReducedMotion()) {
      el.textContent = format(targetValue);
      return;
    }

    const start = performance.now();
    const tick = (now) => {
      const t = Math.min((now - start) / duration, 1);
      const eased = 1 - Math.pow(1 - t, 3);
      el.textContent = format(targetValue * eased);
      if (t < 1) requestAnimationFrame(tick);
    };
    requestAnimationFrame(tick);
  }

  /* 5. Radial Ring & Confidence Arc */
  function setRingPercent(circleEl, circumference, pct) {
    if (!circleEl) return;
    const clamped = Math.max(0, Math.min(100, pct));
    const offset = circumference * (1 - clamped / 100);
    circleEl.style.strokeDashoffset = `${offset}`;
  }

  /* 6. Overview Live Sample Simulator (Front-End Only, Labelled Sample) */
  const SAMPLES = [
    {
      text: "My card was charged twice today and my account looks hacked!!",
      priority: "High",
      badgeClass: "badge-high",
      tone: "Negative Tone",
      toneClass: "tone-negative",
      sla: "< 2 Hours",
      probs: [91, 7, 2],
    },
    {
      text: "My delivery is two days past estimate and tracking has stalled.",
      priority: "Medium",
      badgeClass: "badge-medium",
      tone: "Negative Tone",
      toneClass: "tone-negative",
      sla: "12–24 Hours",
      probs: [14, 78, 8],
    },
    {
      text: "Love the new billing layout, where can I export older receipts?",
      priority: "Low",
      badgeClass: "badge-low",
      tone: "Positive Tone",
      toneClass: "tone-positive",
      sla: "48–72 Hours",
      probs: [4, 12, 84],
    },
  ];

  let sampleTimer = null;
  let sampleIdx = 0;

  function applySampleOutput(sample) {
    const badge = document.getElementById("sampleBadge");
    const tone = document.getElementById("sampleTone");
    const sla = document.getElementById("sampleSla");
    const stage = document.getElementById("sampleStageLabel");
    if (!badge) return;

    badge.textContent = `${sample.priority} Priority`;
    badge.className = `badge ${sample.badgeClass} badge-pop`;
    tone.textContent = sample.tone;
    tone.className = `badge badge-tone ${sample.toneClass}`;
    sla.textContent = sample.sla;
    stage.textContent = "Classified";

    const [h, m, l] = sample.probs;
    document.getElementById("samplePctHigh").textContent = `${h}%`;
    document.getElementById("samplePctMed").textContent = `${m}%`;
    document.getElementById("samplePctLow").textContent = `${l}%`;
    document.getElementById("sampleBarHigh").style.width = `${h}%`;
    document.getElementById("sampleBarMed").style.width = `${m}%`;
    document.getElementById("sampleBarLow").style.width = `${l}%`;
  }

  function startSampleLoop() {
    const textEl = document.getElementById("sampleTypedText");
    const scanEl = document.getElementById("sampleScanLine");
    const stage = document.getElementById("sampleStageLabel");
    if (!textEl || !scanEl) return;

    clearTimeout(sampleTimer);

    if (prefersReducedMotion()) {
      textEl.textContent = SAMPLES[0].text;
      applySampleOutput(SAMPLES[0]);
      return;
    }

    const runCycle = () => {
      const sample = SAMPLES[sampleIdx % SAMPLES.length];
      sampleIdx += 1;
      textEl.textContent = "";
      stage.textContent = "Receiving sample...";

      document.getElementById("sampleBarHigh").style.width = "0%";
      document.getElementById("sampleBarMed").style.width = "0%";
      document.getElementById("sampleBarLow").style.width = "0%";

      let charPos = 0;
      const typeNext = () => {
        charPos += 1;
        textEl.textContent = sample.text.slice(0, charPos);
        if (charPos < sample.text.length) {
          sampleTimer = setTimeout(typeNext, 26);
        } else {
          stage.textContent = "Scanning features...";
          scanEl.classList.remove("scanning");
          void scanEl.offsetWidth;
          scanEl.classList.add("scanning");

          sampleTimer = setTimeout(() => {
            applySampleOutput(sample);
            sampleTimer = setTimeout(runCycle, 3400);
          }, 680);
        }
      };
      typeNext();
    };

    runCycle();
  }

  /* 7. Typewriter for Ticket ID */
  function typeMonoText(el, fullText) {
    if (!el) return;
    if (prefersReducedMotion()) {
      el.textContent = fullText;
      return;
    }
    el.textContent = "";
    let i = 0;
    const step = () => {
      i += 1;
      el.textContent = fullText.slice(0, i);
      if (i < fullText.length) setTimeout(step, 40);
    };
    step();
  }

  window.Motion = {
    prefersReducedMotion,
    initScrollReveals,
    moveNavIndicator,
    initSpotlights,
    animateCount,
    setRingPercent,
    startSampleLoop,
    typeMonoText,
  };

  window.addEventListener("DOMContentLoaded", () => {
    initScrollReveals();
    initSpotlights();
    startSampleLoop();
  });

  window.addEventListener("resize", () => {
    const activeBtn = document.querySelector("#mainNav .nav-btn.active");
    if (activeBtn) moveNavIndicator(activeBtn);
  });
})();