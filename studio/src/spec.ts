export type Scene = { start: number; end: number; headline: string; sub?: string; image?: string };
export type Word = { t: number; text: string }; // word-level caption timing (seconds)
export type VideoSpec = {
  brand: keyof typeof import("./brand").brands;
  width: number; height: number; fps: number; durationSec: number;
  scenes: Scene[]; words: Word[]; narration?: string; music?: string; cta?: string;
};
