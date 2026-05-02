import React from "react";
import { Composition } from "remotion";
import { Shorts9x16 } from "./compositions/Shorts9x16";
import { LongForm16x9 } from "./compositions/LongForm16x9";
import type { ScriptTrack, SceneTiming, VideoProps } from "./types";
import sampleScriptRaw from "./sample-script.json";
import { ensureFonts } from "./load-fonts";

ensureFonts();

const sampleScript = sampleScriptRaw as unknown as { long: ScriptTrack; short: ScriptTrack };

const FPS = 30;

const totalDurationFrames = (
  scenes: number,
  timings: SceneTiming[] | undefined,
  defaultSec: number,
  hookMinSec: number
): number => {
  let total = 0;
  for (let i = 0; i < scenes; i++) {
    const base = timings?.[i]?.durationSec ?? defaultSec;
    const sec = i === 0 ? Math.max(base, hookMinSec) : base;
    total += Math.max(Math.round(sec * FPS), Math.round(FPS * 0.5));
  }
  return Math.max(total, FPS);
};

const shortDefaultProps: VideoProps = {
  track: sampleScript.short,
  variant: "short",
  defaultSecondsPerScene: 5,
  hookMinSec: 3,
};

const longDefaultProps: VideoProps = {
  track: sampleScript.long,
  variant: "long",
  defaultSecondsPerScene: 8,
  hookMinSec: 3,
};

export const Root: React.FC = () => {
  return (
    <>
      <Composition
        id="Shorts9x16"
        component={Shorts9x16}
        durationInFrames={FPS}
        fps={FPS}
        width={1080}
        height={1920}
        defaultProps={shortDefaultProps}
        calculateMetadata={async ({ props }) => {
          const p = props as VideoProps;
          return {
            durationInFrames: totalDurationFrames(
              p.track.scenes.length,
              p.sceneTimings,
              p.defaultSecondsPerScene ?? 5,
              p.hookMinSec ?? 3
            ),
          };
        }}
      />
      <Composition
        id="LongForm16x9"
        component={LongForm16x9}
        durationInFrames={FPS}
        fps={FPS}
        width={1920}
        height={1080}
        defaultProps={longDefaultProps}
        calculateMetadata={async ({ props }) => {
          const p = props as VideoProps;
          return {
            durationInFrames: totalDurationFrames(
              p.track.scenes.length,
              p.sceneTimings,
              p.defaultSecondsPerScene ?? 8,
              p.hookMinSec ?? 3
            ),
          };
        }}
      />
    </>
  );
};
