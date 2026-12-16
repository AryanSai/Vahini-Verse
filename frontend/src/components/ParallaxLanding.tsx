"use client";

import { ArrowRight, BookOpen, Compass, ExternalLink, Layers, Sparkles, User, X } from "lucide-react";
import Link from "next/link";
import { useEffect, useRef } from "react";
import "@/app/parallax.css";

interface QaTextBox {
  label: string;
  color: string;
  fontSize: number;
  fontWeight: number;
  x0: number;
  y0: number;
  x1: number;
  y1: number;
}

declare global {
  interface Window {
    __QA_TEXT_BOXES__?: QaTextBox[];
  }
}

const clamp01 = (v: number) => Math.max(0, Math.min(1, v));
const smoothstep = (a: number, b: number, x: number) => {
  const t = clamp01((x - a) / (b - a));
  return t * t * (3 - 2 * t);
};
const lerp = (a: number, b: number, t: number) => a + (b - a) * t;

export default function ParallaxLanding() {
  const loaderRef = useRef<HTMLDivElement>(null);
  const headerRef = useRef<HTMLElement>(null);
  const dialogRef = useRef<HTMLDialogElement>(null);
  const aboutDialogRef = useRef<HTMLDialogElement>(null);

  // Scene refs
  const s1Ref = useRef<HTMLDivElement>(null);
  const s1SceneRef = useRef<HTMLImageElement>(null);
  const s1MoonRef = useRef<HTMLImageElement>(null);
  const s1TitleRef = useRef<HTMLDivElement>(null);
  const s1MidRef = useRef<HTMLImageElement>(null);
  const s1NearRef = useRef<HTMLImageElement>(null);

  const w1Ref = useRef<HTMLImageElement>(null);

  const s2Ref = useRef<HTMLDivElement>(null);
  const s2SceneRef = useRef<HTMLImageElement>(null);
  const s2MidRef = useRef<HTMLImageElement>(null);
  const s2NearRef = useRef<HTMLImageElement>(null);

  const w2Ref = useRef<HTMLImageElement>(null);

  const s3Ref = useRef<HTMLDivElement>(null);
  const s3SceneRef = useRef<HTMLImageElement>(null);
  const s3MidRef = useRef<HTMLImageElement>(null);
  const s3NearRef = useRef<HTMLImageElement>(null);

  const s4Ref = useRef<HTMLDivElement>(null);
  const s4SceneRef = useRef<HTMLImageElement>(null);
  const s4MidRef = useRef<HTMLImageElement>(null);
  const s4NearRef = useRef<HTMLImageElement>(null);

  const w4LeftRef = useRef<HTMLImageElement>(null);
  const w4RightRef = useRef<HTMLImageElement>(null);

  const s5Ref = useRef<HTMLDivElement>(null);
  const s5SceneRef = useRef<HTMLImageElement>(null);
  const s5MidRef = useRef<HTMLImageElement>(null);
  const s5NearRef = useRef<HTMLImageElement>(null);

  // Copy beat refs
  const beat2Ref = useRef<HTMLDivElement>(null);
  const beat3Ref = useRef<HTMLDivElement>(null);
  const beat4Ref = useRef<HTMLDivElement>(null);
  const beat5Ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const isScreenshot = params.get("screenshot") === "1";
    const pParam = params.get("p");
    const reducedParam = params.get("reducedMotion") === "1";
    const mqlReduced = window.matchMedia("(prefers-reduced-motion: reduce)");
    const mqlCoarse = window.matchMedia("(pointer: coarse)");

    const isReduced = () => reducedParam || mqlReduced.matches;
    const isCoarse = () => mqlCoarse.matches || isReduced();

    let pointerX = 0;
    let pointerY = 0;
    let targetPointerX = 0;
    let targetPointerY = 0;
    let currentP = pParam !== null ? clamp01(parseFloat(pParam) || 0) : 0;
    let targetP = currentP;
    let rafId = 0;

    if (isScreenshot && pParam !== null) {
      const maxScroll = document.documentElement.scrollHeight - window.innerHeight;
      if (maxScroll > 0) {
        window.scrollTo({ top: currentP * maxScroll, behavior: "instant" as ScrollBehavior });
      }
    }

    const toggleActive = (el: HTMLElement | null, active: boolean) => {
      if (!el) return;
      if (active) {
        el.classList.add("is-active");
        el.style.visibility = "visible";
      } else {
        el.classList.remove("is-active");
        el.style.visibility = "hidden";
        el.style.clipPath = "none";
        el.style.filter = "none";
      }
    };

    const updateBeat = (el: HTMLDivElement | null, opacity: number, tyPx = 0) => {
      if (!el) return;
      if (opacity <= 0.01) {
        el.classList.remove("is-visible");
        el.style.opacity = "0";
        el.style.visibility = "hidden";
      } else {
        el.classList.add("is-visible");
        el.style.opacity = opacity.toFixed(3);
        el.style.visibility = "visible";
        const baseTranslate =
          el.classList.contains("vv-beat--center-top") ||
            el.classList.contains("vv-beat--finale")
            ? "translateX(-50%) "
            : "";
        el.style.transform = `${baseTranslate}translate3d(0, ${tyPx.toFixed(1)}px, 0)`;
      }
    };

    const renderFrame = (p: number, px: number, py: number) => {
      const motionScale = isReduced() ? 0 : 1;
      const ptrX = isCoarse() ? 0 : px;
      const ptrY = isCoarse() ? 0 : py;

      // Corner header hidden at p = 0, revealed smoothly after p > 0.03
      if (headerRef.current) {
        const showHeader = p > 0.03;
        headerRef.current.classList.toggle("is-visible", showHeader);
        headerRef.current.inert = !showHeader;
      }

      // SCENE 1: 0.00 -> 0.20
      const s1Active = p <= 0.205;
      toggleActive(s1Ref.current, s1Active);
      if (s1Active) {
        const t = clamp01(p / 0.16);
        if (s1SceneRef.current) {
          const s = lerp(1.02, 1.1, t * motionScale);
          const x = ptrX * -12 + lerp(0, -14, t * motionScale);
          const y = ptrY * -8 + lerp(0, -10, t * motionScale);
          s1SceneRef.current.style.transform = `translate3d(${x.toFixed(1)}px, ${y.toFixed(1)}px, 0) scale(${s.toFixed(4)})`;
        }
        if (s1MoonRef.current) {
          const moonFade = 1 - smoothstep(0.075, 0.135, p);
          const x = ptrX * -4;
          const y = ptrY * -3 + lerp(0, -24, t * motionScale);
          s1MoonRef.current.style.opacity = moonFade.toFixed(3);
          s1MoonRef.current.style.transform = `translate3d(${x.toFixed(1)}px, ${y.toFixed(1)}px, 0) scale(1.02)`;
        }
        if (s1TitleRef.current) {
          const titleFade = 1 - smoothstep(0.075, 0.135, p);
          const titleY = lerp(0, -68, t * motionScale);
          const titleScale = lerp(1, 0.94, t * motionScale);
          s1TitleRef.current.style.opacity = titleFade.toFixed(3);
          s1TitleRef.current.style.transform = `translate3d(${(ptrX * 6).toFixed(1)}px, ${(titleY + ptrY * 4).toFixed(1)}px, 0) scale(${titleScale.toFixed(4)})`;
        }
        if (s1MidRef.current) {
          // Bottom-right grounded telescope: clamp inward, tuck outward freely
          const tx = Math.max(0, ptrX * 22 + lerp(0, 95, t * motionScale));
          const ty = Math.max(0, ptrY * 14 + lerp(0, 65, t * motionScale));
          s1MidRef.current.style.transform = `translate3d(${tx.toFixed(1)}px, ${ty.toFixed(1)}px, 0) scale(1.03)`;
        }
        if (s1NearRef.current) {
          // Bottom-anchored balustrade: clamp upward, allow downward tuck
          const ty = Math.max(-8, ptrY * 26 + lerp(-12, 130, t * motionScale));
          const tx = ptrX * 28;
          s1NearRef.current.style.transform = `translate3d(${tx.toFixed(1)}px, ${ty.toFixed(1)}px, 0) scale(1.06)`;
        }
      }

      // WIPE 1 (p: 0.14 -> 0.20): Pillar sweeps right-to-left, clipping Scene 2 cleanly
      const w1Active = p >= 0.14 && p <= 0.20;
      if (w1Ref.current) {
        if (w1Active) {
          const wt = (p - 0.14) / 0.06;
          const xPct = lerp(68, -68, wt);
          w1Ref.current.style.visibility = "visible";
          w1Ref.current.style.transform = `translate3d(${xPct.toFixed(2)}%, 0, 0) scale(1.06)`;
        } else {
          w1Ref.current.style.visibility = "hidden";
        }
      }

      // SCENE 2: 0.14 -> 0.42
      const s2Active = p >= 0.14 && p <= 0.425;
      toggleActive(s2Ref.current, s2Active);
      if (s2Active && s2Ref.current) {
        if (p < 0.20) {
          const wt = (p - 0.14) / 0.06;
          const clipLeft = clamp01(lerp(100, 0, wt)) * 100;
          s2Ref.current.style.clipPath = `inset(0 0 0 ${clipLeft.toFixed(2)}%)`;
        } else {
          s2Ref.current.style.clipPath = "none";
        }
        const t = clamp01((p - 0.20) / 0.18);
        if (s2SceneRef.current) {
          const s = lerp(1.03, 1.09, t * motionScale);
          s2SceneRef.current.style.transform = `translate3d(${(ptrX * -10).toFixed(1)}px, ${(ptrY * -7 - t * 14 * motionScale).toFixed(1)}px, 0) scale(${s.toFixed(4)})`;
        }
        if (s2MidRef.current) {
          const tx = Math.max(0, ptrX * 20 + lerp(0, 60, t * motionScale));
          const ty = Math.max(0, ptrY * 14 + lerp(0, 48, t * motionScale));
          s2MidRef.current.style.transform = `translate3d(${tx.toFixed(1)}px, ${ty.toFixed(1)}px, 0) scale(1.04)`;
        }
        if (s2NearRef.current) {
          const tx = Math.max(0, ptrX * 32 + lerp(0, 90, t * motionScale));
          s2NearRef.current.style.transform = `translate3d(${tx.toFixed(1)}px, ${(ptrY * 18).toFixed(1)}px, 0) scale(1.05)`;
        }
      }
      const b2Op =
        p < 0.18 ? 0 : p < 0.23 ? smoothstep(0.18, 0.23, p) : 1 - smoothstep(0.35, 0.39, p);
      updateBeat(beat2Ref.current, b2Op, (1 - b2Op) * 18 * motionScale);

      // WIPE 2 (p: 0.36 -> 0.42): Horizontal ledge sweeps bottom-to-top
      const w2Active = p >= 0.36 && p <= 0.42;
      if (w2Ref.current) {
        if (w2Active) {
          const wt = (p - 0.36) / 0.06;
          const yPct = lerp(68, -68, wt);
          w2Ref.current.style.visibility = "visible";
          w2Ref.current.style.transform = `translate3d(0, ${yPct.toFixed(2)}%, 0) scale(1.06)`;
        } else {
          w2Ref.current.style.visibility = "hidden";
        }
      }

      // SCENE 3: 0.36 -> 0.64
      const s3Active = p >= 0.36 && p <= 0.64;
      toggleActive(s3Ref.current, s3Active);
      if (s3Active && s3Ref.current) {
        if (p < 0.42) {
          const wt = (p - 0.36) / 0.06;
          const clipTop = clamp01(lerp(100, 0, wt)) * 100;
          s3Ref.current.style.clipPath = `inset(${clipTop.toFixed(2)}% 0 0 0)`;
        } else if (p > 0.58) {
          // Smooth celestial camera pan upward into Scene 4
          const pt = (p - 0.58) / 0.06;
          const yPan = lerp(0, -100, pt);
          s3Ref.current.style.clipPath = "none";
          s3Ref.current.style.transform = `translate3d(0, ${yPan.toFixed(2)}%, 0)`;
        } else {
          s3Ref.current.style.clipPath = "none";
          s3Ref.current.style.transform = "none";
        }
        const t = clamp01((p - 0.42) / 0.16);
        if (s3SceneRef.current) {
          const s = lerp(1.03, 1.09, t * motionScale);
          s3SceneRef.current.style.transform = `translate3d(${(ptrX * -10).toFixed(1)}px, ${(ptrY * -7).toFixed(1)}px, 0) scale(${s.toFixed(4)})`;
        }
        if (s3MidRef.current) {
          const tx = Math.min(0, ptrX * 20 - lerp(0, 50, t * motionScale));
          const ty = Math.max(0, ptrY * 14 + lerp(0, 45, t * motionScale));
          s3MidRef.current.style.transform = `translate3d(${tx.toFixed(1)}px, ${ty.toFixed(1)}px, 0) scale(1.04)`;
        }
        if (s3NearRef.current) {
          const tx = Math.min(0, ptrX * 30 - lerp(0, 80, t * motionScale));
          s3NearRef.current.style.transform = `translate3d(${tx.toFixed(1)}px, ${(ptrY * 16).toFixed(1)}px, 0) scale(1.05)`;
        }
      }
      const b3Op =
        p < 0.40 ? 0 : p < 0.45 ? smoothstep(0.40, 0.45, p) : 1 - smoothstep(0.56, 0.60, p);
      updateBeat(beat3Ref.current, b3Op, (1 - b3Op) * 18 * motionScale);

      // SCENE 4: 0.58 -> 0.835
      const s4Active = p >= 0.58 && p <= 0.835;
      toggleActive(s4Ref.current, s4Active);
      if (s4Active && s4Ref.current) {
        if (p < 0.64) {
          const pt = (p - 0.58) / 0.06;
          const yPan = lerp(100, 0, pt);
          s4Ref.current.style.transform = `translate3d(0, ${yPan.toFixed(2)}%, 0)`;
        } else {
          s4Ref.current.style.transform = "none";
        }
        const t = clamp01((p - 0.64) / 0.16);
        if (s4SceneRef.current) {
          const s = lerp(1.02, 1.09, t * motionScale);
          s4SceneRef.current.style.transform = `translate3d(${(ptrX * -10).toFixed(1)}px, ${(ptrY * -7).toFixed(1)}px, 0) scale(${s.toFixed(4)})`;
        }
        if (s4MidRef.current) {
          const ty = Math.max(0, ptrY * 18 + lerp(0, 55, t * motionScale));
          s4MidRef.current.style.transform = `translate3d(${(ptrX * 16).toFixed(1)}px, ${ty.toFixed(1)}px, 0) scale(1.05)`;
        }
        if (s4NearRef.current) {
          const ty = Math.max(0, ptrY * 26 + lerp(0, 85, t * motionScale));
          s4NearRef.current.style.transform = `translate3d(${(ptrX * 24).toFixed(1)}px, ${ty.toFixed(1)}px, 0) scale(1.06)`;
        }
      }
      const b4Op =
        p < 0.62 ? 0 : p < 0.67 ? smoothstep(0.62, 0.67, p) : 1 - smoothstep(0.77, 0.81, p);
      updateBeat(beat4Ref.current, b4Op, (1 - b4Op) * 16 * motionScale);

      // WIPE 4 (p: 0.80 -> 0.86): Symmetrical parting observatory shutters
      const w4Active = p >= 0.80 && p <= 0.86;
      if (w4LeftRef.current && w4RightRef.current) {
        if (w4Active) {
          const wt = (p - 0.80) / 0.06;
          let offsetPct = 0;
          if (wt < 0.42) {
            offsetPct = lerp(55, 0, smoothstep(0, 0.42, wt));
          } else if (wt <= 0.58) {
            offsetPct = 0;
          } else {
            offsetPct = lerp(0, 55, smoothstep(0.58, 1, wt));
          }
          w4LeftRef.current.style.visibility = "visible";
          w4RightRef.current.style.visibility = "visible";
          w4LeftRef.current.style.transform = `translate3d(${(-offsetPct).toFixed(2)}%, 0, 0) scale(1.02)`;
          w4RightRef.current.style.transform = `translate3d(${offsetPct.toFixed(2)}%, 0, 0) scale(1.02)`;
        } else {
          w4LeftRef.current.style.visibility = "hidden";
          w4RightRef.current.style.visibility = "hidden";
        }
      }

      // SCENE 5: 0.83 -> 1.00
      const s5Active = p >= 0.83;
      toggleActive(s5Ref.current, s5Active);
      if (s5Active) {
        const t = clamp01((p - 0.86) / 0.14);
        if (s5SceneRef.current) {
          const s = lerp(1.04, 1.1, t * motionScale);
          s5SceneRef.current.style.transform = `translate3d(${(ptrX * -12).toFixed(1)}px, ${(ptrY * -8).toFixed(1)}px, 0) scale(${s.toFixed(4)})`;
        }
        if (s5MidRef.current) {
          const ty = Math.max(0, ptrY * 18 + lerp(28, 0, t * motionScale));
          s5MidRef.current.style.transform = `translate3d(${(ptrX * 18).toFixed(1)}px, ${ty.toFixed(1)}px, 0) scale(1.04)`;
        }
        if (s5NearRef.current) {
          const s = lerp(1.08, 1.02, t * motionScale);
          s5NearRef.current.style.transform = `translate3d(${(ptrX * 26).toFixed(1)}px, ${(ptrY * 18).toFixed(1)}px, 0) scale(${s.toFixed(4)})`;
        }
      }
      const b5Op = p < 0.85 ? 0 : smoothstep(0.85, 0.90, p);
      updateBeat(beat5Ref.current, b5Op, (1 - b5Op) * 14 * motionScale);
    };

    const collectQaTextBoxes = () => {
      const boxes: QaTextBox[] = [];
      const addEl = (label: string, el: Element | null) => {
        if (!el) return;
        const cs = getComputedStyle(el);
        if (cs.visibility === "hidden" || parseFloat(cs.opacity) < 0.15) return;
        const r = el.getBoundingClientRect();
        if (r.width < 2 || r.height < 2) return;
        boxes.push({
          label,
          color: cs.color,
          fontSize: parseFloat(cs.fontSize) || 16,
          fontWeight: parseInt(cs.fontWeight, 10) || 400,
          x0: Math.round(r.left),
          y0: Math.round(r.top),
          x1: Math.round(r.right),
          y1: Math.round(r.bottom),
        });
      };

      addEl("cover-title", s1TitleRef.current?.querySelector("h1") ?? null);
      if (headerRef.current && headerRef.current.classList.contains("is-visible")) {
        addEl("header-wordmark", headerRef.current.querySelector(".vv-wordmark"));
        headerRef.current.querySelectorAll("a, button").forEach((btn, idx) => {
          addEl(`header-action-${idx}`, btn);
        });
      }
      [
        ["beat2", beat2Ref.current],
        ["beat3", beat3Ref.current],
        ["beat4", beat4Ref.current],
        ["beat5", beat5Ref.current],
      ].forEach(([name, wrap]) => {
        const el = wrap as HTMLElement | null;
        if (!el || !el.classList.contains("is-visible")) return;
        addEl(`${name}-headline`, el.querySelector("h2"));
        addEl(`${name}-body`, el.querySelector("p"));
        el.querySelectorAll("a, button").forEach((btn, idx) => {
          addEl(`${name}-btn-${idx}`, btn);
        });
      });

      window.__QA_TEXT_BOXES__ = boxes;
    };

    const onScroll = () => {
      if (isScreenshot && pParam !== null) return;
      const maxScroll = document.documentElement.scrollHeight - window.innerHeight;
      targetP = maxScroll > 0 ? clamp01(window.scrollY / maxScroll) : 0;
    };

    const onPointerMove = (e: PointerEvent) => {
      if (isCoarse()) return;
      targetPointerX = (e.clientX / window.innerWidth - 0.5) * 2;
      targetPointerY = (e.clientY / window.innerHeight - 0.5) * 2;
    };

    window.addEventListener("scroll", onScroll, { passive: true });
    window.addEventListener("pointermove", onPointerMove, { passive: true });

    const tick = () => {
      if (isScreenshot || isReduced()) {
        currentP = targetP;
        pointerX = 0;
        pointerY = 0;
      } else {
        currentP += (targetP - currentP) * 0.14;
        pointerX += (targetPointerX - pointerX) * 0.08;
        pointerY += (targetPointerY - pointerY) * 0.08;
      }
      renderFrame(currentP, pointerX, pointerY);
      rafId = requestAnimationFrame(tick);
    };
    renderFrame(currentP, 0, 0);
    rafId = requestAnimationFrame(tick);

    // Boot loader gated strictly on Beat-0 imgs (complete && naturalWidth > 0) + fonts.ready
    const beat0Imgs = [s1SceneRef.current, s1MidRef.current, s1NearRef.current].filter(
      Boolean
    ) as HTMLImageElement[];

    const waitImg = (img: HTMLImageElement) =>
      new Promise<void>((resolve) => {
        if (img.complete && img.naturalWidth > 0) return resolve();
        const done = () => {
          img.removeEventListener("load", done);
          img.removeEventListener("error", done);
          resolve();
        };
        img.addEventListener("load", done);
        img.addEventListener("error", done);
        setTimeout(done, 3500);
      });

    Promise.all([...beat0Imgs.map(waitImg), document.fonts.ready]).then(() => {
      if (loaderRef.current) {
        if (isScreenshot) {
          loaderRef.current.style.display = "none";
        } else {
          loaderRef.current.classList.add("is-done");
        }
      }

      // Warm-decode offscreen 4K layers asynchronously after Beat 0 boots
      const allImgs = Array.from(document.querySelectorAll<HTMLImageElement>(".vv-layer"));
      allImgs.forEach((img) => {
        if (!beat0Imgs.includes(img) && typeof img.decode === "function") {
          img.decode().catch(() => { });
        }
      });

      if (isScreenshot) {
        requestAnimationFrame(() => {
          requestAnimationFrame(() => {
            renderFrame(currentP, 0, 0);
            collectQaTextBoxes();
            document.body.id = "screenshot-ready";
          });
        });
      }
    });

    return () => {
      cancelAnimationFrame(rafId);
      window.removeEventListener("scroll", onScroll);
      window.removeEventListener("pointermove", onPointerMove);
    };
  }, []);

  const scrollToTop = () => {
    window.scrollTo({ top: 0, behavior: "smooth" });
  };

  return (
    <main className="vv-scroll-track">
      <div id="stage-loader" ref={loaderRef}>
        VahiniVerse
      </div>

      {/* Minimal bar-free corner header (hidden at p = 0) */}
      <header ref={headerRef} className="vv-corner-header">
        <button type="button" onClick={scrollToTop} className="vv-wordmark">
          VahiniVerse
        </button>
        <div className="vv-header-actions">
          <button
            type="button"
            onClick={() => dialogRef.current?.showModal()}
            className="vv-btn-ghost"
          >
            The Seeker&apos;s Guide
          </button>
          <Link href="/explore" className="vv-btn-primary">
            Begin the Quest
            <ArrowRight className="h-4 w-4" />
          </Link>
        </div>
      </header>

      {/* Fixed 2.5D Multi-Plane 4K Stage */}
      <div className="vv-stage" aria-hidden="true">
        <div className="vv-stage-16x9">
          {/* SCENE 1: Opening Cover */}
          <div ref={s1Ref} className="vv-scene is-active">
            <img
              ref={s1SceneRef}
              src="/assets/layers/s1-scene-3840.webp"
              alt=""
              className="vv-layer"
            />
            <img
              ref={s1MoonRef}
              src="/assets/layers/s1-moon-3840.webp"
              alt=""
              className="vv-layer"
            />
            <div ref={s1TitleRef} className="vv-cover-title-wrap">
              <h1 className="vv-cover-title">VahiniVerse</h1>
            </div>
            <img
              ref={s1MidRef}
              src="/assets/layers/s1-mid-3840.webp"
              alt=""
              className="vv-layer"
            />
            <img
              ref={s1NearRef}
              src="/assets/layers/s1-near-3840.webp"
              alt=""
              className="vv-layer"
            />
          </div>

          {/* SCENE 2: Corpus & Idea */}
          <div ref={s2Ref} className="vv-scene">
            <img
              ref={s2SceneRef}
              src="/assets/layers/s2-scene-3840.webp"
              alt=""
              className="vv-layer"
            />
            <img
              ref={s2MidRef}
              src="/assets/layers/s2-mid-3840.webp"
              alt=""
              className="vv-layer"
            />
            <img
              ref={s2NearRef}
              src="/assets/layers/s2-near-3840.webp"
              alt=""
              className="vv-layer"
            />
          </div>

          {/* WIPE 1: Vertical Observatory Pillar */}
          <img
            ref={w1Ref}
            src="/assets/layers/w1-pillar-3840.webp"
            alt=""
            className="vv-layer"
            style={{ visibility: "hidden", zIndex: 12 }}
          />

          {/* SCENE 3: Grounded Hybrid Graph-RAG */}
          <div ref={s3Ref} className="vv-scene">
            <img
              ref={s3SceneRef}
              src="/assets/layers/s3-scene-3840.webp"
              alt=""
              className="vv-layer"
            />
            <img
              ref={s3MidRef}
              src="/assets/layers/s3-mid-3840.webp"
              alt=""
              className="vv-layer"
            />
            <img
              ref={s3NearRef}
              src="/assets/layers/s3-near-3840.webp"
              alt=""
              className="vv-layer"
            />
          </div>

          {/* WIPE 2: Horizontal Stone Ledge */}
          <img
            ref={w2Ref}
            src="/assets/layers/w2-ledge-3840.webp"
            alt=""
            className="vv-layer"
            style={{ visibility: "hidden", zIndex: 16 }}
          />

          {/* SCENE 4: Interactive Features & Cross-Vahini Bridges */}
          <div ref={s4Ref} className="vv-scene">
            <img
              ref={s4SceneRef}
              src="/assets/layers/s4-scene-3840.webp"
              alt=""
              className="vv-layer"
            />
            <img
              ref={s4MidRef}
              src="/assets/layers/s4-mid-3840.webp"
              alt=""
              className="vv-layer"
            />
            <img
              ref={s4NearRef}
              src="/assets/layers/s4-near-3840.webp"
              alt=""
              className="vv-layer"
            />
          </div>

          {/* SCENE 5: Finale */}
          <div ref={s5Ref} className="vv-scene">
            <img
              ref={s5SceneRef}
              src="/assets/layers/s5-scene-3840.webp"
              alt=""
              className="vv-layer"
            />
            <img
              ref={s5MidRef}
              src="/assets/layers/s5-mid-3840.webp"
              alt=""
              className="vv-layer"
            />
            <img
              ref={s5NearRef}
              src="/assets/layers/s5-near-3840.webp"
              alt=""
              className="vv-layer"
            />
          </div>

          {/* WIPE 4: Symmetrical Parting Observatory Dome Shutters */}
          <img
            ref={w4LeftRef}
            src="/assets/layers/w4-door-left-3840.webp"
            alt=""
            className="vv-layer"
            style={{ visibility: "hidden", zIndex: 22 }}
          />
          <img
            ref={w4RightRef}
            src="/assets/layers/w4-door-right-3840.webp"
            alt=""
            className="vv-layer"
            style={{ visibility: "hidden", zIndex: 22 }}
          />
        </div>
      </div>

      {/* Story Copy Beats */}
      <div className="vv-copy-layer">
        <section ref={beat2Ref} className="vv-beat vv-beat--left">
          <h2 className="vv-headline">A Seeker&apos;s Atlas of the Inner Worlds</h2>
          <p className="vv-body">
            Sri Sathya Sai Baba&apos;s fifteen Vahini discourses are rivers of
            wisdom for those journeying inward. VahiniVerse charts these sixteen
            volumes and 3,248 passages into a living sky of 7,885 canonical
            concepts, showing how devotion, dharma, and self-inquiry illuminate
            one another.
          </p>
        </section>

        <section ref={beat3Ref} className="vv-beat vv-beat--right">
          <h2 className="vv-headline">Guided Directly by His Spoken Words</h2>
          <p className="vv-body">
            Every question on your quest is answered through 768-dimensional
            semantic search and one-hop knowledge graph traversal. The guide
            cites exact Vahini chapters and page numbers, keeping every
            reflection faithful to the original text.
          </p>
        </section>

        <section ref={beat4Ref} className="vv-beat vv-beat--center-top">
          <h2 className="vv-headline">Chart Paths Through Fifteen Constellations</h2>
          <p className="vv-body">
            Follow 839 cross-Vahini bridge concepts across a revolving 3D
            starfield, explore Sanskrit and English terms side by side, trace
            paths between virtues, and converse with the grounded companion.
          </p>
        </section>

        <section ref={beat5Ref} className="vv-beat vv-beat--finale">
          <h2 className="vv-headline">Begin Your Journey Into the Vahinis</h2>
          <p className="vv-body">
            Step into the revolving night sky to wander among all fifteen Vahini
            constellations, open any star to read its source passages, and ask
            questions on your inner quest.
          </p>
          <div className="vv-finale-actions">
            <Link href="/explore" className="vv-btn-primary">
              Begin the Quest
              <ArrowRight className="h-4 w-4" />
            </Link>
            <button
              type="button"
              onClick={() => dialogRef.current?.showModal()}
              className="vv-btn-ghost"
            >
              The Seeker&apos;s Guide
            </button>
          </div>
          <div className="mt-4 flex flex-wrap items-center justify-center gap-3">
            <a
              href="https://github.com/AryanSai/Vahini-Verse"
              target="_blank"
              rel="noopener noreferrer"
              className="vv-btn-ghost"
            >
              GitHub
              <ExternalLink className="h-3.5 w-3.5" />
            </a>
            <button
              type="button"
              onClick={() => aboutDialogRef.current?.showModal()}
              className="vv-btn-ghost"
            >
              <User className="h-3.5 w-3.5" />
              About Project &amp; Me
            </button>
          </div>
        </section>
      </div>

      {/* Native Dialog Modal: The Seeker's Guide & Corpus */}
      <dialog ref={dialogRef} className="vv-dialog">
        <div className="flex items-start justify-between gap-4 border-b border-amber-400/20 pb-4">
          <div>
            <h3 className="font-display text-2xl font-semibold text-amber-100">
              The Seeker&apos;s Guide to VahiniVerse
            </h3>
            <p className="mt-1 text-sm text-slate-300">
              How Sri Sathya Sai Baba&apos;s teachings are mapped and grounded
            </p>
          </div>
          <button
            type="button"
            onClick={() => dialogRef.current?.close()}
            className="rounded-lg border border-slate-700/70 p-1.5 text-slate-300 hover:border-amber-400/50 hover:text-amber-100"
            aria-label="Close dialog"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="mt-5 grid gap-3 sm:grid-cols-3">
          <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-3.5">
            <div className="flex items-center gap-2 text-xs font-medium text-amber-300">
              <Compass className="h-3.5 w-3.5" />
              Constellations
            </div>
            <div className="mt-1 font-display text-2xl font-semibold text-slate-100">
              15 Vahinis
            </div>
            <p className="mt-0.5 text-xs text-slate-400">
              16 source PDFs, 396 sections, 3,248 embedded passages
            </p>
          </div>
          <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-3.5">
            <div className="flex items-center gap-2 text-xs font-medium text-sky-300">
              <Layers className="h-3.5 w-3.5" />
              Canonical Graph
            </div>
            <div className="mt-1 font-display text-2xl font-semibold text-slate-100">
              7,885 Concepts
            </div>
            <p className="mt-0.5 text-xs text-slate-400">
              839 cross-Vahini bridges and 2,740 typed relationships
            </p>
          </div>
          <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-3.5">
            <div className="flex items-center gap-2 text-xs font-medium text-emerald-300">
              <BookOpen className="h-3.5 w-3.5" />
              Grounded Retrieval
            </div>
            <div className="mt-1 font-display text-2xl font-semibold text-slate-100">
              5.00 / 5.00
            </div>
            <p className="mt-0.5 text-xs text-slate-400">
              Evaluated RAG faithfulness with strict passage citations
            </p>
          </div>
        </div>

        <div className="mt-5 space-y-3 text-sm leading-relaxed text-slate-300">
          <p>
            <strong className="text-amber-200">1. Structure-Aware Ingestion:</strong>{" "}
            PyMuPDF extracts sections, page numbers, italicized Sanskrit terms, and
            back-of-book glossaries. Deterministic and LLM extractors map 14,543
            surface aliases into canonical concepts with typed relations such as{" "}
            <span className="font-mono-telemetry text-xs text-sky-300">LEADS_TO</span>,{" "}
            <span className="font-mono-telemetry text-xs text-sky-300">CULTIVATES</span>, and{" "}
            <span className="font-mono-telemetry text-xs text-sky-300">ALLEVIATES</span>.
          </p>
          <p>
            <strong className="text-amber-200">2. Hybrid Vector + Graph-Hop RAG:</strong>{" "}
            Queries run 768-dimensional cosine vector search alongside 1-hop Neo4j
            concept traversal, merged via Reciprocal Rank Fusion and scoped by
            Vahini intent.
          </p>
          <p>
            <strong className="text-amber-200">3. Revolving Night-Sky Explorer:</strong>{" "}
            Every Vahini becomes a living constellation in a 3D night sky. Click any
            constellation to zoom into its sections and concepts, inspect source
            passages, or ask the grounded chatbot.
          </p>
        </div>

        <div className="mt-6 flex flex-wrap items-center justify-end gap-3 border-t border-slate-800 pt-4">
          <button
            type="button"
            onClick={() => dialogRef.current?.close()}
            className="vv-btn-ghost"
          >
            Close
          </button>
          <Link href="/explore" className="vv-btn-primary">
            <Sparkles className="h-4 w-4" />
            Open Constellation Explorer
          </Link>
        </div>
      </dialog>

      {/* Native Dialog Modal: About the Project & Creator */}
      <dialog ref={aboutDialogRef} className="vv-dialog">
        <div className="flex items-start justify-between gap-4 border-b border-amber-400/20 pb-4">
          <div>
            <h3 className="font-display text-2xl font-semibold text-amber-100">
              About VahiniVerse &amp; Creator
            </h3>
            <p className="mt-1 text-sm text-slate-300">
              Project vision, engineering stack, and the builder behind it
            </p>
          </div>
          <button
            type="button"
            onClick={() => aboutDialogRef.current?.close()}
            className="rounded-lg border border-slate-700/70 p-1.5 text-slate-300 hover:border-amber-400/50 hover:text-amber-100"
            aria-label="Close About dialog"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="mt-5 space-y-5 text-sm leading-relaxed text-slate-300">
          <div className="rounded-xl border border-slate-800 bg-slate-900/55 p-4">
            <h4 className="font-display text-lg font-semibold text-amber-200">
              Why VahiniVerse Exists
            </h4>
            <p className="mt-1.5">
              Sri Sathya Sai Baba&apos;s fifteen <em>Vahini</em> volumes span hundreds
              of pages of spiritual philosophy, parables, and scriptural
              commentary. VahiniVerse was created to help seekers explore these
              teachings as a connected universe rather than isolated PDFs:
              every concept, Sanskrit term, metaphor, and citation is linked in
              Neo4j so answers remain grounded in the original source passages.
            </p>
          </div>

          <div className="rounded-xl border border-slate-800 bg-slate-900/55 p-4">
            <h4 className="font-display text-lg font-semibold text-amber-200">
              About Me
            </h4>
            <p className="mt-1.5">
              Built by <strong className="text-amber-100">Aryan Sai</strong>, an
              AI engineer and alumnus of Sri Sathya Sai Educational Institutions,
              exploring how knowledge graphs, hybrid retrieval, and interactive
              3D interfaces can make timeless texts more approachable and
              verifiable.
            </p>
            <div className="mt-3 flex flex-wrap gap-2.5">
              <a
                href="https://github.com/AryanSai/Vahini-Verse"
                target="_blank"
                rel="noopener noreferrer"
                className="vv-btn-ghost"
              >
                Vahini-Verse on GitHub
                <ExternalLink className="h-3.5 w-3.5" />
              </a>
              <a
                href="https://github.com/AryanSai"
                target="_blank"
                rel="noopener noreferrer"
                className="vv-btn-ghost"
              >
                @AryanSai
                <ExternalLink className="h-3.5 w-3.5" />
              </a>
              <a
                href="https://www.linkedin.com/in/aryansai/"
                target="_blank"
                rel="noopener noreferrer"
                className="vv-btn-ghost"
              >
                LinkedIn
                <ExternalLink className="h-3.5 w-3.5" />
              </a>
            </div>
          </div>
        </div>

        <div className="mt-6 flex flex-wrap items-center justify-end gap-3 border-t border-slate-800 pt-4">
          <button
            type="button"
            onClick={() => aboutDialogRef.current?.close()}
            className="vv-btn-ghost"
          >
            Close
          </button>
          <Link href="/explore" className="vv-btn-primary">
            Begin the Quest
            <ArrowRight className="h-4 w-4" />
          </Link>
        </div>
      </dialog>
    </main>
  );
}
