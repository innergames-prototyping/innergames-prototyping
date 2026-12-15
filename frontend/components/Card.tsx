import type { ReactNode } from "react";
import styles from "./Card.module.css";

/*
  The white box with a hairline border that every Version 5 screen is built
  from. It is not a Figma component, it is a shape the frames repeat, so the
  two things that actually change between them are props:

    padding  "sm" 20px   the steps panel on the processing screen
             "md" 24px   most cards
             "lg" 40px   the welcome card
    radius   "card"      8px, the smaller panels
             "surface"   12px, the big cards

  Anything else about a card belongs to the screen, not to the card.
*/

type CardPadding = "sm" | "md" | "lg";
type CardRadius = "card" | "surface";

const paddingClass: Record<CardPadding, string> = {
  sm: styles.padSm,
  md: styles.padMd,
  lg: styles.padLg,
};

const radiusClass: Record<CardRadius, string> = {
  card: styles.radiusCard,
  surface: styles.radiusSurface,
};

interface CardProps {
  padding?: CardPadding;
  radius?: CardRadius;
  className?: string;
  children: ReactNode;
}

export function Card({
  padding = "md",
  radius = "surface",
  className,
  children,
}: CardProps) {
  const classes = [styles.card, paddingClass[padding], radiusClass[radius], className]
    .filter(Boolean)
    .join(" ");

  return <div className={classes}>{children}</div>;
}
