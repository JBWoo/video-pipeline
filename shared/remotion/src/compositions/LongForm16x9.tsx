import React from "react";
import { AbsoluteFill, Audio, Img, Series, staticFile, useVideoConfig } from "remotion";

const narrationSrc = (url: string): string =>
  url.startsWith("http") || url.startsWith("/") ? url : staticFile(url);
import { SceneView } from "../components/Scene";
import { THEMES } from "../components/blocks/common";
import type { VideoProps } from "../types";

export const LongForm16x9: React.FC<VideoProps> = ({
  track,
  defaultSecondsPerScene = 8,
  sceneTimings,
  narrationAudioUrl,
  hookMinSec = 3,
  bgmFile = "bgm/ambient_calm.mp3",
  theme = "dark_blue",
  heroImage,
}) => {
  const { fps } = useVideoConfig();

  const framesFor = (i: number): number => {
    const base = sceneTimings?.[i]?.durationSec ?? defaultSecondsPerScene;
    const min = i === 0 ? hookMinSec : 0;
    return Math.max(Math.round(Math.max(base, min) * fps), Math.round(fps * 0.5));
  };

  return (
    <AbsoluteFill>
      <AbsoluteFill style={{ background: THEMES[theme].bg }} />
      {heroImage ? (
        <AbsoluteFill>
          <Img
            src={staticFile(heroImage)}
            style={{ width: "100%", height: "100%", objectFit: "cover", filter: "blur(4px)" }}
          />
          <AbsoluteFill style={{ background: "rgba(0,0,0,0.72)" }} />
        </AbsoluteFill>
      ) : null}
      <Audio src={staticFile(bgmFile)} volume={0.05} loop />
      {narrationAudioUrl ? <Audio src={narrationSrc(narrationAudioUrl)} volume={1.0} /> : null}
      <Series>
        {track.scenes.map((scene, i) => (
          <Series.Sequence key={i} durationInFrames={framesFor(i)}>
            <SceneView scene={scene} index={i} total={track.scenes.length} variant="long" themeKey={theme} />
          </Series.Sequence>
        ))}
      </Series>
    </AbsoluteFill>
  );
};
