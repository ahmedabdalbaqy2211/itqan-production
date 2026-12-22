import React from "react";
import { Composition } from "remotion";
import { Film } from "./Film";
import { TIMELINE } from "./timeline";
import cfg from "../config.json";

const portrait = cfg.variants.portrait;
const landscape = cfg.variants.landscape;

export const FilmRoot: React.FC = () => (
  <>
    <Composition
      id={cfg.composition}
      component={Film}
      durationInFrames={TIMELINE.totalFrames}
      fps={TIMELINE.fps}
      width={portrait.width}
      height={portrait.height}
    />
    <Composition
      id={cfg.composition + "Landscape"}
      component={Film}
      durationInFrames={TIMELINE.totalFrames}
      fps={TIMELINE.fps}
      width={landscape.width}
      height={landscape.height}
    />
  </>
);

