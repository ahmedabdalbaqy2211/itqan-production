// The timeline is data, not code: timeline.json is the single source of truth
// and every script reads that file. This module only types it for the renderer.
import data from "./timeline.json";

export type Word = { text: string; at: number; line: number; size: number };
export type Shot = {
  img: string;
  from: number;
  to: number;
  z?: number[];
  x?: number;
  y?: number;
  subject?: string;
  caption?: string;
  words?: Word[];
};
export type Timeline = {
  fps: number;
  totalFrames: number;
  end_card_seconds?: number;
  shots: Shot[];
};

export const TIMELINE: Timeline = data as Timeline;

