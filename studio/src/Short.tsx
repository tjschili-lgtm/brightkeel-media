import React from "react";
import { AbsoluteFill, Audio, Img, Sequence, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { brands } from "./brand";
import type { VideoSpec } from "./spec";

const Pop: React.FC<{ children: React.ReactNode; delay?: number }> = ({ children, delay = 0 }) => {
  const f = useCurrentFrame(); const { fps } = useVideoConfig();
  const s = spring({ frame: f - delay, fps, config: { damping: 14, stiffness: 140 } });
  return <div style={{ transform: `scale(${0.85 + 0.15 * s}) translateY(${(1 - s) * 40}px)`, opacity: s }}>{children}</div>;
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
      {spec.scenes.map((s, i) => (
        <Sequence key={i} from={Math.round(s.start * fps)} durationInFrames={Math.max(1, Math.round((s.end - s.start) * fps))}>
          <AbsoluteFill style={{ padding: `${b.safeTop}px 70px ${b.safeBottom + 220}px`, justifyContent: "center", alignItems: "center", textAlign: "center" }}>
            {s.image && <Img src={staticFile(s.image)} style={{ width: 820, height: 820, objectFit: "cover", borderRadius: 36, marginBottom: 50, boxShadow: "0 30px 80px #0008" }} />}
            <Pop><div style={{ fontSize: 96, fontWeight: 700, lineHeight: 1.05 }}>{s.headline}</div></Pop>
            {s.sub && <Pop delay={6}><div style={{ fontSize: 44, marginTop: 28, color: b.muted }}>{s.sub}</div></Pop>}
          </AbsoluteFill>
        </Sequence>
      ))}
      <div style={{ position: "absolute", bottom: b.safeBottom, width: "100%", textAlign: "center", padding: "0 60px", boxSizing: "border-box" }}>
        <span style={{ fontSize: b.captionSize, fontWeight: 700, textShadow: "0 4px 24px #000c" }}>
          {win.map((w, i) => <span key={i} style={{ color: i === win.length - 1 ? b.accent : b.text }}>{w.text} </span>)}
        </span>
      </div>
      {spec.cta && t > spec.durationSec - 3 && (
        <div style={{ position: "absolute", bottom: b.safeBottom - 200, width: "100%", textAlign: "center", fontSize: 40, color: b.accent }}>{spec.cta}</div>
      )}
    </AbsoluteFill>
  );
};
