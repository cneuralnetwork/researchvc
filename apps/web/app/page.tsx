import type { Metadata, Viewport } from "next";
import { LandingPage } from "@/components/landing/landing-page";

export const metadata: Metadata = {
  title: { absolute: "ResearchVC — version control for scientific research" },
  description:
    "Track runs and their provenance, datasets, manuscripts, claims and the evidence linking them as immutable, " +
    "branchable history. Local-first, Git-compatible, AI optional.",
};

export const viewport: Viewport = { themeColor: "#08090b" };

export default function Home() {
  return <LandingPage />;
}
