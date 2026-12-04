import {
  BadgeCheck,
  Database,
  FileText,
  FlaskConical,
  History,
  LayoutDashboard,
  Lightbulb,
  MessageSquare,
  Milestone,
  Network,
  Package,
  Plug,
  Settings,
  ShieldAlert,
  type LucideIcon,
} from "lucide-react";

export interface NavItem {
  label: string;
  href: string; // relative to /org/project
  icon: LucideIcon;
  keywords?: string;
}

export const NAV: NavItem[] = [
  { label: "Overview", href: "", icon: LayoutDashboard, keywords: "home dashboard" },
  { label: "Research History", href: "/history", icon: History, keywords: "commits log" },
  { label: "Research Graph", href: "/graph", icon: Network, keywords: "provenance lineage" },
  { label: "Experiments", href: "/experiments", icon: FlaskConical, keywords: "runs metrics" },
  { label: "Datasets", href: "/datasets", icon: Database, keywords: "data versions" },
  { label: "Manuscripts", href: "/manuscripts", icon: FileText, keywords: "paper latex" },
  { label: "Claims & Evidence", href: "/claims", icon: BadgeCheck, keywords: "claims evidence" },
  { label: "Hypotheses", href: "/hypotheses", icon: Lightbulb },
  { label: "Research Decisions", href: "/decisions", icon: Milestone, keywords: "timeline" },
  { label: "Reviews", href: "/reviews", icon: MessageSquare, keywords: "reviewer rebuttal" },
  { label: "Releases", href: "/releases", icon: Package, keywords: "submission" },
  { label: "Audit", href: "/audit", icon: ShieldAlert, keywords: "findings checks" },
  { label: "Integrations", href: "/integrations", icon: Plug, keywords: "github webhook" },
  { label: "Settings", href: "/settings", icon: Settings, keywords: "members tokens ai" },
];
