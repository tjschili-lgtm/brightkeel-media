import React from "react";
import { Composition } from "remotion";
import { Short } from "./Short";
import type { VideoSpec } from "./spec";

const demo: VideoSpec = {
  brand: "hidden_mechanics", width: 1080, height: 1920, fps: 30, durationSec: 6,
  scenes: [{ start: 0, end: 3, headline: "3 turns : 1 turn", sub: "Gear ratio, explained" }, { start: 3, end: 6, headline: "Torque trades for speed" }],
  words: [{ t: 0.2, text: "Three" }, { t: 0.6, text: "turns" }, { t: 1.0, text: "of" }, { t: 1.2, text: "one" }, { t: 1.6, text: "gear" }, { t: 2.0, text: "make" }, { t: 2.4, text: "one" }, { t: 2.8, text: "turn" }],
  cta: "Hidden Mechanics",
};
export const Root: React.FC = () => (
  <Composition id="Short" component={Short as React.FC<any>} width={1080} height={1920} fps={30} durationInFrames={180}
    defaultProps={demo}
    calculateMetadata={({ props }: any) => ({ durationInFrames: Math.round(props.durationSec * props.fps), fps: props.fps, width: props.width, height: props.height })} />
);
