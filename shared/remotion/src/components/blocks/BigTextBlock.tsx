import React from "react";
import { useCurrentFrame, useVideoConfig, spring, interpolate } from "remotion";
import type { BigText } from "../../types";
import { COLORS, accentColor } from "./common";

export const BigTextBlock: React.FC<{ block: BigText; variant: "long" | "short" }> = ({
  block,
  variant,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const s = spring({ fps, frame, config: { damping: 16, stiffness: 120 } });
  const op = interpolate(s, [0, 1], [0, 1]);
  const ty = interpolate(s, [0, 1], [24, 0]);

  const isShorts = variant === "short";
  const color = accentColor(block.emphasis ?? "normal");

  return (
    <div
      style={{
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        gap: isShorts ? 32 : 24,
        padding: isShorts ? "0 80px" : "0 160px",
        opacity: op,
        transform: `translateY(${ty}px)`,
      }}
    >
      <div
        style={{
          fontSize: isShorts ? 80 : 80,
          fontWeight: 800,
          color,
          textAlign: "center",
          lineHeight: 1.28,
          wordBreak: "keep-all",
          textShadow: "0 8px 24px rgba(0,0,0,0.55)",
        }}
      >
        {block.text}
      </div>
      {block.subtitle ? (
        <div
          style={{
            fontSize: isShorts ? 36 : 32,
            color: COLORS.muted,
            textAlign: "center",
          }}
        >
          {block.subtitle}
        </div>
      ) : null}
    </div>
  );
};
