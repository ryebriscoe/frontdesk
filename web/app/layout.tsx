import type { Metadata } from "next";
import { Barlow_Semi_Condensed, Public_Sans } from "next/font/google";

import "./globals.css";

// Downloaded at build time and served from our own site, not from Google (UI-STYLE 3).
const barlow = Barlow_Semi_Condensed({
  weight: "600",
  subsets: ["latin"],
  variable: "--font-barlow",
});
const publicSans = Public_Sans({
  weight: ["400", "600"],
  subsets: ["latin"],
  variable: "--font-public-sans",
});

export const metadata: Metadata = {
  title: "FrontDesk",
  description: "Court rentals, from the first message to the last session.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en" className={`${barlow.variable} ${publicSans.variable}`}>
      <body>{children}</body>
    </html>
  );
}
