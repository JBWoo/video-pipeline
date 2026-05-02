import React from "react";
import { useCurrentFrame, useVideoConfig, interpolate, Easing } from "remotion";
import { FONT } from "./blocks/common";

type Props = {
  text: string;
  variant: "long" | "short";
};

export const Caption: React.FC<Props> = ({ text, variant }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const isShorts = variant === "short";

  const opacity = interpolate(frame, [0, Math.round(fps * 0.25)], [0, 1], {
    extrapolateRight: "clamp",
    easing: Easing.out(Easing.ease),
  });

  const fontSize = isShorts ? 42 : 32;
  const bottom = isShorts ? 140 : 60;
  const maxWidth = isShorts ? 900 : 1600;
  const paddingH = isShorts ? 40 : 36;
  const paddingV = isShorts ? 20 : 14;

  return (
    <div
      style={{
        position: "absolute",
        bottom,
        left: 0,
        right: 0,
        display: "flex",
        justifyContent: "center",
        opacity,
      }}
    >
      <div
        style={{
          maxWidth,
          backgroundColor: "rgba(0, 0, 0, 0.72)",
          borderRadius: 12,
          padding: `${paddingV}px ${paddingH}px`,
          fontFamily: FONT,
          fontSize,
          fontWeight: 600,
          color: "#f1f5f9",
          lineHeight: 1.5,
          textAlign: "center",
          letterSpacing: 0.5,
          wordBreak: "keep-all",
          overflowWrap: "break-word",
        }}
      >
        {text}
      </div>
    </div>
  );
};
