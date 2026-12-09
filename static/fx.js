"use strict";
// Decorative motion only. app.js renders everything; FX wraps it. With reduced motion, missing GSAP,
// or any failure here, FX does nothing and the page stays fully usable.
// Patterns (Rebuild Recipe names): preloader counter -> panel lift, line/char rise reveal, text scramble/decode,
// magnetic button, marquee that reacts to scroll, film grain (CSS), clip-path / line-draw reveals,
// page transition overlay, smooth scroll base (Lenis + ScrollTrigger), one WebGL stage.

(() => {
  const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const finePointer = matchMedia("(hover: hover) and (pointer: fine)").matches;
  const ready = !reduced && window.gsap && window.ScrollTrigger;
  let lenis = null;
  let pendingWipe = false;
  let cleanups = [];

  const noop = { enter() {}, routeStart() {}, top() { scrollTo(0, 0); } };
  if (!ready) { window.FX = noop; return; }
  gsap.registerPlugin(ScrollTrigger);

  // ---- smooth scroll: desktop pointer only, and never on pages with a form (native scroll there) ----
  const lenisTick = (t) => lenis?.raf(t * 1000);
  function smooth(on) {
    if (on && !lenis && finePointer && window.Lenis) {
      lenis = new Lenis();
      lenis.on("scroll", ScrollTrigger.update);
      gsap.ticker.add(lenisTick);
      gsap.ticker.lagSmoothing(0);
    } else if (!on && lenis) {
      gsap.ticker.remove(lenisTick);
      lenis.destroy();
      lenis = null;
    }
  }

  // ---- preloader: first visit only, about 1.1 s ------------------------------------------------
  const pre = document.getElementById("preloader");
  if (pre && !localStorage.getItem("lf_intro_seen")) {
    localStorage.setItem("lf_intro_seen", "1");
    const count = pre.querySelector(".count");
    pre.classList.add("on");
    const n = { v: 0 };
    gsap.timeline({ onComplete: () => pre.classList.remove("on") })
      .to(n, { v: 100, duration: 0.7, ease: "power2.inOut", onUpdate: () => { count.textContent = Math.round(n.v); } })
      .to(pre, { yPercent: -100, duration: 0.4, ease: "power3.in" });
  }

  // ---- helpers ---------------------------------------------------------------------------------
  function splitWords(el) {
    if (el.dataset.split) return [];
    el.dataset.split = "1";
    el.setAttribute("aria-label", el.textContent.trim()); // the visible words become decorative copies
    const inners = [];
    const walk = (node) => {
      for (const child of [...node.childNodes]) {
        if (child.nodeType === 3) {
          const frag = document.createDocumentFragment();
          child.textContent.split(/(\s+)/).forEach((part) => {
            if (!part) return;
            if (/^\s+$/.test(part)) { frag.append(part); return; }
            const outer = document.createElement("span");
            outer.className = "w";
            outer.setAttribute("aria-hidden", "true");
            const inner = document.createElement("span");
            inner.className = "wi";
            inner.textContent = part;
            outer.append(inner);
            inners.push(inner);
            frag.append(outer);
          });
          child.replaceWith(frag);
        } else if (child.nodeType === 1) walk(child);
      }
    };
    walk(el);
    return inners;
  }

  const GLYPHS = "ABCDEFGHJKLMNPQRSTUVWXYZ0123456789#%";
  function scramble(el) {
    const final = el.dataset.scramble;
    const t = { p: 0 };
    gsap.to(t, {
      p: 1, duration: 0.9, ease: "power1.out",
      onUpdate: () => {
        const fixed = Math.floor(final.length * t.p);
        el.textContent = final.slice(0, fixed) + [...final.slice(fixed)]
          .map((ch) => (ch === " " ? " " : GLYPHS[(Math.random() * GLYPHS.length) | 0])).join("");
      },
      onComplete: () => { el.textContent = final; },
    });
  }

  function magnetic(el) {
    const x = gsap.quickTo(el, "x", { duration: 0.4, ease: "power3.out" });
    const y = gsap.quickTo(el, "y", { duration: 0.4, ease: "power3.out" });
    const move = (e) => {
      const r = el.getBoundingClientRect();
      x((e.clientX - r.left - r.width / 2) * 0.3);
      y((e.clientY - r.top - r.height / 2) * 0.3);
    };
    const leave = () => { x(0); y(0); };
    el.addEventListener("mousemove", move);
    el.addEventListener("mouseleave", leave);
  }

  function marquee(track) {
    const half = track.scrollWidth / 2;
    let x = 0;
    let boost = 0;
    const st = ScrollTrigger.create({ onUpdate: (self) => { boost = Math.min(Math.abs(self.getVelocity()) / 300, 8); } });
    const tick = (_, dt) => {
      boost *= 0.92;
      x = gsap.utils.wrap(-half, 0, x - (0.04 + boost * 0.04) * dt);
      track.style.transform = `translate3d(${x}px,0,0)`;
    };
    gsap.ticker.add(tick);
    cleanups.push(() => { gsap.ticker.remove(tick); st.kill(); });
  }

  // ---- WebGL hero: paper grain + red scanner lens ----------------------------------------------
  const FRAG = `precision mediump float;
uniform vec2 r; uniform float t; uniform vec2 m;
float hash(vec2 p){ return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float noise(vec2 p){ vec2 i = floor(p), f = fract(p); f = f * f * (3. - 2. * f);
  return mix(mix(hash(i), hash(i + vec2(1., 0.)), f.x), mix(hash(i + vec2(0., 1.)), hash(i + 1.), f.x), f.y); }
void main(){
  vec2 a = vec2(r.x / r.y, 1.);
  vec2 p = gl_FragCoord.xy / r * a;
  float n = noise(p * 3. + t * .03) * .6 + noise(p * 11. - t * .05) * .3 + hash(gl_FragCoord.xy + fract(t)) * .1;
  vec3 col = vec3(.949, .941, .918) - (n - .5) * .07;
  float d = length(p - m * a);
  float lens = smoothstep(.03, .0, abs(d - .2)) * .8 + smoothstep(.2, .0, d) * .25;
  gl_FragColor = vec4(mix(col, vec3(.91, .267, .102), lens * .4), 1.);
}`;
  const VERT = "attribute vec2 v; void main(){ gl_Position = vec4(v, 0., 1.); }";

  function heroGL(canvas) {
    const weak = innerWidth < 700 || (navigator.hardwareConcurrency || 8) < 4 || navigator.connection?.saveData;
    if (weak) return;
    const gl = canvas.getContext("webgl", { antialias: false, alpha: false, powerPreference: "low-power" });
    if (!gl) return;
    const shader = (type, src) => { const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s); return s; };
    const prog = gl.createProgram();
    gl.attachShader(prog, shader(gl.VERTEX_SHADER, VERT));
    gl.attachShader(prog, shader(gl.FRAGMENT_SHADER, FRAG));
    gl.linkProgram(prog);
    if (!gl.getProgramParameter(prog, gl.LINK_STATUS)) return; // CSS gradient stays
    gl.useProgram(prog);
    gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
    const loc = gl.getAttribLocation(prog, "v");
    gl.enableVertexAttribArray(loc);
    gl.vertexAttribPointer(loc, 2, gl.FLOAT, false, 0, 0);
    const u = { r: gl.getUniformLocation(prog, "r"), t: gl.getUniformLocation(prog, "t"), m: gl.getUniformLocation(prog, "m") };
    const size = () => {
      const dpr = Math.min(devicePixelRatio || 1, 1.5);
      canvas.width = Math.round(canvas.clientWidth * dpr);
      canvas.height = Math.round(canvas.clientHeight * dpr);
      gl.viewport(0, 0, canvas.width, canvas.height);
    };
    size();
    const target = { x: 0.72, y: 0.55 };
    const lens = { x: 0.72, y: 0.55 };
    let pointer = false;
    const onMove = (e) => {
      const rect = canvas.getBoundingClientRect();
      target.x = (e.clientX - rect.left) / rect.width;
      target.y = 1 - (e.clientY - rect.top) / rect.height;
      pointer = true;
    };
    if (finePointer) addEventListener("pointermove", onMove, { passive: true });
    let visible = true;
    let raf = 0;
    const t0 = performance.now();
    const frame = (now) => {
      raf = 0;
      if (!visible || document.hidden) return;
      const t = (now - t0) / 1000;
      if (!pointer) { target.x = 0.65 + Math.cos(t * 0.21) * 0.2; target.y = 0.5 + Math.sin(t * 0.17) * 0.25; }
      lens.x += (target.x - lens.x) * 0.06;
      lens.y += (target.y - lens.y) * 0.06;
      gl.uniform2f(u.r, canvas.width, canvas.height);
      gl.uniform1f(u.t, t);
      gl.uniform2f(u.m, lens.x, lens.y);
      gl.drawArrays(gl.TRIANGLES, 0, 3);
      raf = requestAnimationFrame(frame);
    };
    const wake = () => { if (!raf && visible && !document.hidden) raf = requestAnimationFrame(frame); };
    const io = new IntersectionObserver(([e]) => { visible = e.isIntersecting; wake(); });
    io.observe(canvas);
    document.addEventListener("visibilitychange", wake);
    addEventListener("resize", size);
    canvas.classList.add("on");
    wake();
    cleanups.push(() => {
      cancelAnimationFrame(raf);
      io.disconnect();
      document.removeEventListener("visibilitychange", wake);
      removeEventListener("resize", size);
      removeEventListener("pointermove", onMove);
      gl.getExtension("WEBGL_lose_context")?.loseContext();
    });
  }

  // ---- per render ------------------------------------------------------------------------------
  function enter(root) {
    cleanups.forEach((fn) => fn());
    cleanups = [];
    ScrollTrigger.getAll().forEach((st) => st.kill());
    smooth(!root.querySelector("form"));

    if (pendingWipe) {
      pendingWipe = false;
      gsap.fromTo("#wipe", { scaleY: 1, transformOrigin: "bottom" }, { scaleY: 0, duration: 0.3, ease: "power2.inOut" });
    }
    const words = root.querySelectorAll("h1").length ? splitWords(root.querySelector("h1")) : [];
    if (words.length) gsap.from(words, { yPercent: 110, duration: 0.8, ease: "power3.out", stagger: 0.05, delay: 0.1 });

    root.querySelectorAll("[data-scramble]").forEach(scramble);
    root.querySelectorAll("[data-count]").forEach((el) => {
      const n = { v: 0 };
      gsap.to(n, { v: Number(el.dataset.count), duration: 1.2, ease: "power2.out", onUpdate: () => { el.textContent = Math.round(n.v); } });
    });
    if (finePointer) root.querySelectorAll(".magnetic").forEach(magnetic);
    root.querySelectorAll(".marquee-track").forEach(marquee);

    const cards = root.querySelectorAll(".card");
    if (cards.length) {
      ScrollTrigger.batch(cards, {
        start: "top 92%", once: true,
        onEnter: (batch) => gsap.fromTo(batch, { clipPath: "inset(0 0 100% 0)" },
          { clipPath: "inset(0 0 0% 0)", duration: 0.7, ease: "power3.out", stagger: 0.07, clearProps: "clipPath" }),
      });
    }
    root.querySelectorAll(".rule").forEach((el) => gsap.from(el, {
      scaleX: 0, duration: 0.9, ease: "power3.out", scrollTrigger: { trigger: el, start: "top 92%", once: true },
    }));

    const canvas = root.querySelector(".hero canvas");
    if (canvas) (window.requestIdleCallback || setTimeout)(() => { if (canvas.isConnected) heroGL(canvas); });
    ScrollTrigger.refresh();
  }

  window.FX = {
    enter,
    routeStart() { pendingWipe = true; },
    top() { lenis ? lenis.scrollTo(0, { immediate: true }) : scrollTo(0, 0); },
  };
})();
