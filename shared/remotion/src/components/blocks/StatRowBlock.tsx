import React from "react";
import { useCurrentFrame, useVideoConfig, spring, interpolate } from "remotion";
import type { StatRow } from "../../types";
import { COLORS } from "./common";

export const StatRowBlock: React.FC<{ block: StatRow; variant: "long" | "short" }> = ({
  block,
  variant,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const isShorts = variant === "short";
  const valueSize = isShorts ? 140 : 130;
  const labelSize = isShorts ? 36 : 32;

  return (
    <div
      style={{
        display: "flex",
        justifyContent: "center",
        gap: isShorts ? 60 : 120,
        padding: isShorts ? "0 60px" : "0 120px",
        flexWrap: "wrap",
      }}
    >
      {block.stats.map((s, i) => {
        const delay = i * 8;
        const sp = spring({ fps, frame: Math.max(0, frame - delay), config: { damping: 16, stiffness: 120 } });
        const op = interpolate(sp, [0, 1], [0, 1]);
        const scale = interpolate(sp, [0, 1], [0.7, 1]);
        const color = i === 0 ? COLORS.gold : i === 1 ? COLORS.blue : COLORS.green;
        return (
          <div
            key={i}
            style={{
              display: "flex",
              flexDirection: "column",
              alignItems: "center",
              gap: 12,
              opacity: op,
              transform: `scale(${scale})`,
            }}
          >
            <div
              style={{
                fontSize: valueSize,
                fontWeight: 900,
                color,
                letterSpacing: -1,
                textShadow: `0 12px 30px ${color}33`,
                lineHeight: 1,
              }}
            >
              {s.value}
            </div>
            <div
              style={{
                fontSize: labelSize,
                color: COLORS.muted,
                fontWeight: 600,
              }}
            >
              {s.label}
            </div>
          </div>
        );
      })}
    </div>
  );
};
