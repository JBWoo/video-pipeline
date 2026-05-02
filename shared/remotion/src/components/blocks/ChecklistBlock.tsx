import React from "react";
import { useCurrentFrame, useVideoConfig, spring, interpolate } from "remotion";
import type { Checklist } from "../../types";
import { COLORS } from "./common";

const Check: React.FC<{ size: number; color: string }> = ({ size, color }) => (
  <svg width={size} height={size} viewBox="0 0 24 24">
    <circle cx="12" cy="12" r="11" fill={color} />
    <path
      d="M7 12.5l3 3 7-7"
      stroke="#0f172a"
      strokeWidth="3"
      strokeLinecap="round"
      strokeLinejoin="round"
      fill="none"
    />
  </svg>
);

export const ChecklistBlock: React.FC<{ block: Checklist; variant: "long" | "short" }> = ({
  block,
  variant,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const isShorts = variant === "short";
  const iconSize = isShorts ? 64 : 56;
  const textSize = isShorts ? 56 : 48;

  return (
    <div
      style={{
        display: "flex",
        flexDirection: "column",
        gap: isShorts ? 32 : 28,
        padding: isShorts ? "0 120px" : "0 240px",
        width: "100%",
      }}
    >
      {block.items.map((item, i) => {
        const delay = i * 10;
        const s = spring({ fps, frame: Math.max(0, frame - delay), config: { damping: 14, stiffness: 110 } });
        const op = interpolate(s, [0, 1], [0, 1]);
        const tx = interpolate(s, [0, 1], [-60, 0]);
        return (
          <div
            key={i}
            style={{
              display: "flex",
              alignItems: "center",
              gap: 32,
              opacity: op,
              transform: `translateX(${tx}px)`,
            }}
          >
            <Check size={iconSize} color={COLORS.green} />
            <div
              style={{
                fontSize: textSize,
                fontWeight: 700,
                color: COLORS.text,
                lineHeight: 1.3,
                wordBreak: "keep-all",
              }}
            >
              {item}
            </div>
          </div>
        );
      })}
    </div>
  );
};
