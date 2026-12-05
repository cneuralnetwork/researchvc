import { Inter, Inter_Tight, Instrument_Serif, JetBrains_Mono } from "next/font/google";

// next/font downloads these at build time and serves them from this origin: visitors'
// browsers never contact Google.
const display = Inter_Tight({ subsets: ["latin"], weight: ["500", "600"], variable: "--font-lp-display-face" });
const sans = Inter({ subsets: ["latin"], weight: ["400", "500", "600"], variable: "--font-lp-sans-face" });
const serif = Instrument_Serif({ subsets: ["latin"], weight: "400", style: "italic", variable: "--font-lp-serif-face" });
const mono = JetBrains_Mono({ subsets: ["latin"], weight: ["400", "500", "600"], variable: "--font-lp-mono-face" });

export const landingFontVars = [display.variable, sans.variable, serif.variable, mono.variable].join(" ");
