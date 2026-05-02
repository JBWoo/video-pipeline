import React from "react";
import type { VisualBlock } from "../../types";
import { TitleCardBlock } from "./TitleCardBlock";
import { BigTextBlock } from "./BigTextBlock";
import { CounterBlock } from "./CounterBlock";
import { ChecklistBlock } from "./ChecklistBlock";
import { StatRowBlock } from "./StatRowBlock";
import { CalloutBlock } from "./CalloutBlock";

export const VisualBlockRenderer: React.FC<{
  block: VisualBlock;
  variant: "long" | "short";
}> = ({ block, variant }) => {
  switch (block.type) {
    case "title_card":
      return <TitleCardBlock block={block} variant={variant} />;
    case "big_text":
      return <BigTextBlock block={block} variant={variant} />;
    case "counter":
      return <CounterBlock block={block} variant={variant} />;
    case "checklist":
      return <ChecklistBlock block={block} variant={variant} />;
    case "stat_row":
      return <StatRowBlock block={block} variant={variant} />;
    case "callout":
      return <CalloutBlock block={block} variant={variant} />;
  }
};
