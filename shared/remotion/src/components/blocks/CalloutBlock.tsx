import React from "react";
import { useCurrentFrame, useVideoConfig, spring, interpolate } from "remotion";
import type { Callout } from "../../types";
import { Icon } from "../Icon";
import { COLORS } from "./common";

export const CalloutBlock: React.FC<{ block: Callout; variant: "long" | "short" }> = ({
  block,
  variant,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const s = spring({ fps, frame, config: { damping: 14, stiffness: 110 } });
  const op = interpolate(s, [0, 1], [0, 1]);
  const scale = interpolate(s, [0, 1], [0.8, 1]);

  const isShorts = variant === "short";
  const iconSize = isShorts ? 160 : 140;
  const textSize = isShorts ? 64 : 56;

  return (
    <div
      style={{
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        gap: isShorts ? 40 : 32,
        padding: isShorts ? "0 80px" : "0 160px",
        opacity: op,
        transform: `scale(${scale})`,
      }}
    >
      <Icon name={block.icon ?? "info"} size={iconSize} color={COLORS.gold} />
      <div
        style={{
          fontSize: textSize,
          fontWeight: 700,
          color: COLORS.text,
          textAlign: "center",
          lineHeight: 1.3,
          wordBreak: "keep-all",
        }}
      >
        {block.text}
      </div>
    </div>
  );
};
