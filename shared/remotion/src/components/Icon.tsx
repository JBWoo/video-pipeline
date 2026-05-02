import React from "react";
import type { IconName } from "../types";

type Props = { name: IconName; size?: number; color?: string };

const strokeProps = (color: string) => ({
  fill: "none" as const,
  stroke: color,
  strokeWidth: 2.2,
  strokeLinecap: "round" as const,
  strokeLinejoin: "round" as const,
});

export const Icon: React.FC<Props> = ({ name, size = 80, color = "#fbbf24" }) => {
  const p = strokeProps(color);
  switch (name) {
    case "question":
      return (
        <svg width={size} height={size} viewBox="0 0 24 24">
          <circle cx="12" cy="12" r="10" {...p} />
          <path d="M9.1 9a3 3 0 0 1 5.8 1c0 2-3 2.5-3 4.5" {...p} />
          <circle cx="12" cy="18" r="0.6" fill={color} />
        </svg>
      );
    case "warning":
      return (
        <svg width={size} height={size} viewBox="0 0 24 24">
          <path d="M12 3L1.5 21h21L12 3z" {...p} />
          <path d="M12 10v5" {...p} />
          <circle cx="12" cy="18" r="0.6" fill={color} />
        </svg>
      );
    case "info":
      return (
        <svg width={size} height={size} viewBox="0 0 24 24">
          <circle cx="12" cy="12" r="10" {...p} />
          <path d="M12 11v6" {...p} />
          <circle cx="12" cy="8" r="0.6" fill={color} />
        </svg>
      );
    case "check":
      return (
        <svg width={size} height={size} viewBox="0 0 24 24">
          <circle cx="12" cy="12" r="10" {...p} />
          <path d="M7.5 12.5l3 3 6-6" {...p} />
        </svg>
      );
    case "arrow":
      return (
        <svg width={size} height={size} viewBox="0 0 24 24">
          <path d="M5 12h14" {...p} />
          <path d="M13 6l6 6-6 6" {...p} />
        </svg>
      );
    case "magnifier":
      return (
        <svg width={size} height={size} viewBox="0 0 24 24">
          <circle cx="11" cy="11" r="7" {...p} />
          <path d="M16.5 16.5L21 21" {...p} />
        </svg>
      );
    case "lightbulb":
      return (
        <svg width={size} height={size} viewBox="0 0 24 24">
          <path d="M9 18h6" {...p} />
          <path d="M10 21h4" {...p} />
          <path d="M12 3a6 6 0 0 0-4 10.5c1 1 1.5 2 1.5 3h5c0-1 .5-2 1.5-3A6 6 0 0 0 12 3z" {...p} />
        </svg>
      );
  }
};
