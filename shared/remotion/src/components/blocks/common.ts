export const COLORS = {
  bg: "linear-gradient(135deg, #0f172a 0%, #1e293b 50%, #0b1220 100%)",
  text: "#f1f5f9",
  muted: "#94a3b8",
  gold: "#fbbf24",
  red: "#ef4444",
  green: "#22c55e",
  blue: "#3b82f6",
};

// 템플릿 동일성 회피용 배경 테마 로테이션 (YT inauthentic content 정책 대응).
// 같은 채널 내에서 영상마다 다른 톤을 주입 — 렌더 시 run_id 해시로 선택.
export const THEMES = {
  dark_blue: {
    bg: "linear-gradient(135deg, #0f172a 0%, #1e293b 50%, #0b1220 100%)",
    text: "#f1f5f9",
    muted: "#94a3b8",
  },
  warm_earth: {
    bg: "linear-gradient(135deg, #1a1410 0%, #2d2419 50%, #0f0b08 100%)",
    text: "#faf3e8",
    muted: "#a89a82",
  },
  cool_teal: {
    bg: "linear-gradient(135deg, #0b1c1f 0%, #103035 50%, #071518 100%)",
    text: "#e8f5f2",
    muted: "#7ea8a5",
  },
} as const;

export type ThemeKey = keyof typeof THEMES;

export const FONT =
  "'Pretendard', 'Noto Sans KR', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif";

export const accentColor = (
  key: "default" | "red" | "green" | "gold" | "blue" | "highlight" | "warning" | "normal"
): string => {
  switch (key) {
    case "red":
    case "warning":
      return COLORS.red;
    case "green":
      return COLORS.green;
    case "gold":
    case "highlight":
      return COLORS.gold;
    case "blue":
      return COLORS.blue;
    default:
      return COLORS.text;
  }
};
