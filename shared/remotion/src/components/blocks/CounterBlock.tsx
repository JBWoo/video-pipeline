import React from "react";
import { useCurrentFrame, useVideoConfig, spring, interpolate } from "remotion";
import type { Counter } from "../../types";
import { COLORS, accentColor } from "./common";

const TrendArrow: React.FC<{ trend: "up" | "down" | "flat"; color: string; size: number }> = ({
  trend,
  color,
  size,
}) => {
  const rotate = trend === "up" ? -45 : trend === "down" ? 45 : 0;
  if (trend === "flat") {
    return (
      <svg width={size} height={size} viewBox="0 0 24 24">
        <path
          d="M4 12h16"
          stroke={color}
          strokeWidth="3"
          strokeLinecap="round"
          fill="none"
        />
      </svg>
    );
  }
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" style={{ transform: `rotate(${rotate}deg)` }}>
      <path
        d="M5 12h14M13 6l6 6-6 6"
        stroke={color}
        strokeWidth="3"
        strokeLinecap="round"
        strokeLinejoin="round"
        fill="none"
      />
    </svg>
  );
};

export const CounterBlock: React.FC<{ block: Counter; variant: "long" | "short" }> = ({
  block,
  variant,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const s = spring({ fps, frame, config: { damping: 15, stiffness: 110 } });
  const op = interpolate(s, [0, 1], [0, 1]);
  const scale = interpolate(s, [0, 1], [0.6, 1]);

  const isShorts = variant === "short";
  const color = accentColor(block.color ?? "default");

  return (
    <div
      style={{
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        gap: isShorts ? 28 : 24,
        opacity: op,
      }}
    >
      {block.label ? (
        <div
          style={{
            fontSize: isShorts ? 40 : 36,
            color: COLORS.muted,
            fontWeight: 600,
            textAlign: "center",
            padding: isShorts ? "0 60px" : "0 120px",
          }}
        >
          {block.label}
        </div>
      ) : null}
      <div
        style={{
          display: "flex",
          alignItems: "center",
          gap: isShorts ? 30 : 40,
          transform: `scale(${scale})`,
        }}
      >
        <div
          style={{
            fontSize: isShorts ? 180 : 200,
            fontWeight: 900,
            color,
            letterSpacing: -2,
            textShadow: `0 16px 40px ${color}33`,
            lineHeight: 1,
          }}
        >
          {block.value}
        </div>
        {block.trend ? (
          <TrendArrow trend={block.trend} color={color} size={isShorts ? 80 : 96} />
        ) : null}
      </div>
    </div>
  );
};
