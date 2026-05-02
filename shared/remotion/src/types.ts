export type TitleCard = {
  type: "title_card";
  title: string;
  subtitle?: string | null;
};

export type BigText = {
  type: "big_text";
  text: string;
  emphasis?: "normal" | "highlight" | "warning" | "gold";
  subtitle?: string | null;
};

export type Counter = {
  type: "counter";
  value: string;
  label?: string | null;
  trend?: "up" | "down" | "flat" | null;
  color?: "default" | "red" | "green" | "gold" | "blue";
};

export type Checklist = {
  type: "checklist";
  items: string[];
};

export type StatRow = {
  type: "stat_row";
  stats: { label: string; value: string }[];
};

export type IconName =
  | "question"
  | "warning"
  | "info"
  | "check"
  | "arrow"
  | "magnifier"
  | "lightbulb";

export type Callout = {
  type: "callout";
  text: string;
  icon?: IconName;
};

export type VisualBlock =
  | TitleCard
  | BigText
  | Counter
  | Checklist
  | StatRow
  | Callout;

export type Scene = {
  text: string;
  visual: VisualBlock;
};

export type ScriptTrack = {
  hook: string;
  body: string;
  cta: string;
  scenes: Scene[];
};

export type SceneTiming = {
  durationSec: number;
  startSec: number;
};

export type VideoProps = {
  track: ScriptTrack;
  variant: "long" | "short";
  defaultSecondsPerScene?: number;
  /** 씬별 duration (TTS 기반). 미지정 시 defaultSecondsPerScene 균등. */
  sceneTimings?: SceneTiming[];
  /** 전체 narration wav. 파이프라인에서 절대 경로 또는 staticFile 키로 주입. */
  narrationAudioUrl?: string;
  /** Hook 씬 최소 표시 시간 (초). 기본 3초. */
  hookMinSec?: number;
  /** BGM 파일 경로 (staticFile 기준). 미지정 시 bgm/ambient_calm.mp3 사용. */
  bgmFile?: string;
  /** 배경 테마 키 (common.ts THEMES). 미지정 시 dark_blue. */
  theme?: "dark_blue" | "warm_earth" | "cool_teal";
  /** Gemini 생성 hero 이미지 경로 (staticFile 기준, 딤 처리 후 배경 레이어). */
  heroImage?: string;
};
