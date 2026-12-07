import React from "react";
import { AbsoluteFill, Audio, Img, Sequence, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { brands } from "./brand";
import type { VideoSpec } from "./spec";

const Pop: React.FC<{ children: React.ReactNode; delay?: number }> = ({ children, delay = 0 }) => {
  const f = useCurrentFrame(); const { fps } = useVideoConfig();
  const s = spring({ frame: f - delay, fps, config: { damping: 14, stiffness: 140 } });
  return <div style={{ transform: `scale(${0.85 + 0.15 * s}) translateY(${(1 - s) * 40}px)`, opacity: s }}>{children}</div>;
};

const KenBurns: React.FC<{ src: string; dur: number; dir: number; fit: string; bg: string }> = ({ src, dur, dir, fit, bg }) => {
  const f = useCurrentFrame();
  const z = interpolate(f, [0, dur], dir ? [1.12, 1.0] : [1.0, 1.12]);
  const x = interpolate(f, [0, dur], dir ? [-20, 20] : [20, -20]);
  return (<AbsoluteFill style={{ background: bg }}>
    {fit === "contain" && <Img src={staticFile(src)} style={{ position: "absolute", width: "100%", height: "100%", objectFit: "cover", filter: "blur(40px) brightness(.5)", transform: "scale(1.2)" }} />}
    <Img src={staticFile(src)} style={{ width: "100%", height: "100%", objectFit: fit as any, transform: `scale(${z}) translateX(${x}px)` }} />
  </AbsoluteFill>);
};

export const Short: React.FC<VideoSpec> = (spec) => {
  const b = brands[spec.brand]; const frame = useCurrentFrame(); const { fps } = useVideoConfig();
  const t = frame / fps;
  const drift = interpolate(frame, [0, spec.durationSec * fps], [0, 60]);
  // current caption window: last 4 words up to now, active word highlighted
  const idx = spec.words.reduce((a, w, i) => (w.t <= t ? i : a), -1);
  const win = spec.words.slice(Math.max(0, idx - 3), idx + 1);
  return (
    <AbsoluteFill style={{ background: `linear-gradient(160deg, ${b.bg} 0%, ${b.bg2} 100%)`, fontFamily: b.font, color: b.text }}>
      <AbsoluteFill style={{ background: `radial-gradient(circle at 70% ${30 + drift / 4}%, ${b.accent}22, transparent 55%)` }} />
      {spec.music && <Audio src={staticFile(spec.music)} volume={(f) => (spec.narration ? 0.14 : 0.6) * interpolate(f, [0, 20], [0, 1], { extrapolateRight: "clamp" })} />}
      {spec.narration && <Audio src={staticFile(spec.narration)} />}
      <div style={{ position: "absolute", top: b.safeTop - 120, width: "100%", textAlign: "center", letterSpacing: 8, fontSize: 28, color: b.accent }}>{b.logoText}</div>
      {spec.scenes.map((s, i) => {
        const dur = Math.max(1, Math.round((s.end - s.start) * fps));
        const layout = s.layout ?? (s.image ? "photo" : "type");
        return (
        <Sequence key={i} from={Math.round(s.start * fps)} durationInFrames={dur}>
          {layout === "photo" && s.image && <KenBurns src={s.image} dur={dur} dir={i % 2} fit={s.fit ?? "cover"} bg={b.bg} />}
          {layout === "photo" && <AbsoluteFill style={{ background: "linear-gradient(180deg, #0000 40%, #000b 100%)" }} />}
          <AbsoluteFill style={{ padding: `${b.safeTop}px 70px ${b.safeBottom + 220}px`, justifyContent: layout === "photo" ? "flex-start" : "center", alignItems: "center", textAlign: "center" }}>
            {layout === "quote" && <Pop><div style={{ fontSize: 200, color: b.accent, lineHeight: 0.6, height: 110 }}>“</div></Pop>}
            <Pop><div style={{ fontSize: layout === "quote" ? 70 : layout === "price" ? 150 : 92, fontWeight: 700, lineHeight: 1.08, textShadow: layout === "photo" ? "0 6px 30px #000c" : undefined }}>{s.headline}</div></Pop>
            {s.sub && <Pop delay={6}><div style={{ fontSize: 44, marginTop: 28, color: layout === "photo" ? b.text : b.muted, textShadow: layout === "photo" ? "0 4px 20px #000c" : undefined, whiteSpace: "pre-line" }}>{s.sub}</div></Pop>}
            {s.by && <Pop delay={14}><div style={{ fontSize: 38, marginTop: 30, color: b.accent }}>{s.by}</div></Pop>}
          </AbsoluteFill>
        </Sequence>); })}
      {spec.narration && <div style={{ position: "absolute", bottom: b.safeBottom, width: "100%", textAlign: "center", padding: "0 60px", boxSizing: "border-box" }}>
        <span style={{ fontSize: b.captionSize, fontWeight: 700, textShadow: "0 4px 24px #000c" }}>
          {win.map((w, i) => <span key={i} style={{ color: i === win.length - 1 ? b.accent : b.text }}>{w.text} </span>)}
        </span>
      </div>}
      {spec.cta && t > spec.durationSec - 3 && (
        <div style={{ position: "absolute", bottom: b.safeBottom, width: "100%", textAlign: "center", fontSize: 40, color: b.accent }}>{spec.cta}</div>
      )}
    </AbsoluteFill>
  );
};
