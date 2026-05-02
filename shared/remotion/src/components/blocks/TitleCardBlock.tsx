import React from "react";
import { useCurrentFrame, useVideoConfig, spring, interpolate } from "remotion";
import type { TitleCard } from "../../types";
import { COLORS } from "./common";

export const TitleCardBlock: React.FC<{ block: TitleCard; variant: "long" | "short" }> = ({
  block,
  variant,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const s = spring({ fps, frame, config: { damping: 14, stiffness: 110 } });
  const op = interpolate(s, [0, 1], [0, 1]);
  const ty = interpolate(s, [0, 1], [30, 0]);

  const isShorts = variant === "short";
  return (
    <div
      style={{
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        gap: isShorts ? 40 : 28,
        padding: isShorts ? "0 80px" : "0 160px",
        opacity: op,
        transform: `translateY(${ty}px)`,
      }}
    >
      <div
        style={{
          fontSize: isShorts ? 96 : 108,
          fontWeight: 900,
          color: COLORS.text,
          textAlign: "center",
          lineHeight: 1.2,
          wordBreak: "keep-all",
          textShadow: "0 10px 30px rgba(0,0,0,0.6)",
        }}
      >
        {block.title}
      </div>
      {block.subtitle ? (
        <div
          style={{
            fontSize: isShorts ? 40 : 36,
            color: COLORS.gold,
            fontWeight: 600,
            textAlign: "center",
          }}
        >
          {block.subtitle}
        </div>
      ) : null}
    </div>
  );
};
