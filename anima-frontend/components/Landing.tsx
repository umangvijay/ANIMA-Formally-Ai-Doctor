"use client";

import dynamic from "next/dynamic";
import { useEffect, useState } from "react";
import { MODULES, MODULE_ORDER, ModuleId } from "@/lib/modules";

const Scene = dynamic(() => import("@/components/Scene"), { ssr: false });

const SPEEDS = [0.5, 1, 2, 5];

export default function Landing() {
  const [selected, setSelected] = useState<ModuleId | null>(null);
  const [night, setNight] = useState(true);
  const [speed, setSpeed] = useState(1);
  const [reduced, setReduced] = useState(false);

  useEffect(() => {
    const mq = window.matchMedia("(prefers-reduced-motion: reduce)");
    const apply = () => setReduced(mq.matches);
    apply();
    mq.addEventListener("change", apply);
    return () => mq.removeEventListener("change", apply);
  }, []);

  useEffect(() => {
    document.documentElement.setAttribute("data-theme", night ? "night" : "day");
  }, [night]);

  const effectiveSpeed = reduced ? 0 : speed;
  const mod = selected ? MODULES[selected] : null;

  return (
    <>
      <Scene selected={selected} night={night} speed={effectiveSpeed} onSelect={setSelected} />
      <div className="vignette" />

      <div className="shell">
        {/* ---------------- top nav ---------------- */}
        <nav className="nav">
          <a
            className="brand"
            href="#"
            onClick={(e) => {
              e.preventDefault();
              setSelected(null);
            }}
          >
            ANIMA<em>.</em>
          </a>
          <div className="navlinks">
            {MODULE_ORDER.map((id) => (
              <button
                key={id}
                className="navlink"
                data-active={selected === id}
                onClick={() => setSelected(id)}
              >
                {MODULES[id].dockName}
              </button>
            ))}
            <button className="navlink" onClick={() => setSelected(null)}>
              Docs
            </button>
          </div>
          <div className="navright">
            <button className="themetoggle" onClick={() => setNight((v) => !v)}>
              {night ? "☾ Clinical Light" : "☼ Deep Night"}
            </button>
            <button className="signin">Sign in →</button>
          </div>
        </nav>

        {/* ---------------- HUD row ---------------- */}
        <div className="hudrow">
          <div className="hud">
            <span className="dot" />
            Nervous system · 3 cores active · 72 bpm
          </div>
          <div className="speed" role="group" aria-label="System tempo">
            <span className="label">TEMPO</span>
            {SPEEDS.map((s) => (
              <button
                key={s}
                className="speedbtn"
                data-active={speed === s}
                onClick={() => setSpeed(s)}
              >
                {s}x
              </button>
            ))}
          </div>
        </div>

        {/* ---------------- hero / telemetry ---------------- */}
        <div className="band">
          {!mod && (
            <section className="hero">
              <p className="eyebrow">Anima · the life inside the machine</p>
              <h1 className="display">One body of knowledge.</h1>
              <p className="lede">
                A doctor that <strong>listens to your body</strong> — and an operating system with
                reflexes that work while you sleep. Same memory, same nervous system, nothing
                hardcoded.
              </p>
              <div className="ctarow">
                <button className="cta" onClick={() => setSelected("ascula")}>
                  Meet Auscula →
                </button>
                <button className="ghost" onClick={() => setSelected("agentos")}>
                  Enter agent OS
                </button>
              </div>
              <p className="hint">Click the heart, the nerve paths or the cortex to zoom in</p>
            </section>
          )}

          {mod && (
            <aside className="panel">
              <div className="panelcard" key={mod.id}>
                <button
                  className="close"
                  aria-label="Close panel"
                  onClick={() => setSelected(null)}
                >
                  ✕
                </button>
                <p className="eyebrow">{mod.eyebrow}</p>
                <h2>{mod.title}</h2>
                <div className="tags">
                  {mod.tags.map((t) => (
                    <span className="tag" key={t}>
                      {t}
                    </span>
                  ))}
                </div>
                <p>{mod.para}</p>
                <div className="facts">
                  {mod.facts.map((f) => (
                    <div className="fact" key={f.k}>
                      <span className="k">{f.k}</span>
                      <span className="v">{f.v}</span>
                    </div>
                  ))}
                </div>
                <p className="featlabel">{mod.featLabel}</p>
                <div className="chips">
                  {mod.features.map((f) => (
                    <span className="chip" key={f}>
                      {f}
                    </span>
                  ))}
                </div>
                <p className="panelmeta">{mod.meta}</p>
                <button className="cta">{mod.cta}</button>
              </div>
            </aside>
          )}
        </div>

        {/* ---------------- bottom dock ---------------- */}
        <div className="dockrow">
          <div className="readout">
            Nerve path: sinus rhythm · sync 98.2%
            <span className="spacer" />
            <span className="live">Autonomic drift: active</span>
          </div>
          <div className="dock" role="tablist" aria-label="Modules">
            <button
              className="dockchip"
              data-active={selected === null}
              onClick={() => setSelected(null)}
            >
              <span className="name">
                <span className="pin" />
                FUSION
              </span>
              <span className="sub">all systems</span>
            </button>
            {MODULE_ORDER.map((id) => {
              const m = MODULES[id];
              return (
                <button
                  key={id}
                  className="dockchip"
                  data-active={selected === id}
                  onClick={() => setSelected(id)}
                >
                  <span className="name">
                    <span className="pin" />
                    {m.dockName}
                  </span>
                  <span className="sub">{m.dockSub}</span>
                </button>
              );
            })}
          </div>
          <div className="readout" style={{ visibility: "hidden" }} aria-hidden>
            spacer
          </div>
        </div>
      </div>
    </>
  );
}
