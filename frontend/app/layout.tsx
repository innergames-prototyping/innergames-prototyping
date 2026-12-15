import type { Metadata } from "next";
import { Manrope } from "next/font/google";
import "./globals.css";

/*
  Manrope is the type family used in the Version 5 wireframe.
  next/font/google self-hosts it, so there is no extra dependency and no
  request to Google at runtime.
*/
const manrope = Manrope({
  subsets: ["latin"],
  weight: ["400", "500", "600", "700"],
  variable: "--font-manrope",
  display: "swap",
});

/*
  The tab title.

  "template" puts every screen's own title in front of the product name, so
  a tab reads "Saved games, InnerGames playtime review" instead of the same
  six words on every screen. That matters more than it looks: the title is
  the first thing a screen reader announces after a move, and it is how
  anybody tells six open tabs apart.

  "default" is what a screen that sets no title of its own gets.
*/
export const metadata: Metadata = {
  title: {
    default: "InnerGames playtime review",
    template: "%s, InnerGames playtime review",
  },
  description:
    "Estimates how long one session of a board game lasts and how often it finishes inside one lesson.",
};

export default function RootLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en" className={manrope.variable}>
      <body>{children}</body>
    </html>
  );
}
