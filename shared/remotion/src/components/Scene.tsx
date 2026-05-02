import React from "react";
import { AbsoluteFill } from "remotion";
import type { Scene as SceneT } from "../types";
import { VisualBlockRenderer } from "./blocks";
import { Caption } from "./Caption";
import { FONT, THEMES, type ThemeKey } from "./blocks/common";

type Props = {
  scene: SceneT;
  index: number;
  total: number;
  variant: "long" | "short";
  themeKey?: ThemeKey;
};

export const SceneView: React.FC<Props> = ({
  scene,
  index,
  total,
  variant,
  themeKey = "dark_blue",
}) => {
  const isShorts = variant === "short";
  const theme = THEMES[themeKey];
  return (
    <AbsoluteFill
      style={{
        color: theme.text,
        fontFamily: FONT,
        justifyContent: "center",
        alignItems: "center",
      }}
    >
      <div
        style={{
          position: "absolute",
          top: isShorts ? 100 : 70,
          left: 0,
          right: 0,
          textAlign: "center",
          color: theme.muted,
          fontSize: isShorts ? 28 : 22,
          fontWeight: 600,
          letterSpacing: 3,
        }}
      >
        {String(index + 1).padStart(2, "0")} / {String(total).padStart(2, "0")}
      </div>

      <VisualBlockRenderer block={scene.visual} variant={variant} />
      <Caption text={scene.text} variant={variant} />
    </AbsoluteFill>
  );
};
