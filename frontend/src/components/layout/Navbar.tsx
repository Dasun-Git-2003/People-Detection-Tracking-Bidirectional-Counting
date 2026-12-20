import {
  Box,
  Cpu,
  FileBarChart2,
  Home,
  Info,
  Radar,
  Settings,
} from "lucide-react";
import type { HealthInfo } from "../../types";
import type { NavTab } from "./Sidebar";

interface NavbarProps {
  health: HealthInfo | null;
  activeTab: NavTab;
  onSelectTab: (tab: NavTab) => void;
}

const TOP_TABS: { id: NavTab; label: string; icon: typeof Home }[] = [
  { id: "analyze", label: "Analyze", icon: Home },
  { id: "results", label: "Results", icon: FileBarChart2 },
  { id: "settings", label: "Settings", icon: Settings },
  { id: "about", label: "About", icon: Info },
];

export function Navbar({ health, activeTab, onSelectTab }: NavbarProps) {
  const deviceLabel = health?.device || "CPU";

  return (
    <header className="sticky top-0 z-30 w-full overflow-hidden border-b border-indigo-100 bg-white shadow-[0_1px_12px_rgba(30,41,82,0.05)]">
      {/* Subtle decorative purple-blue wave accent at top-right matching reference */}
      <svg
        viewBox="0 0 360 72"
        fill="none"
        className="pointer-events-none absolute right-0 top-0 h-full w-72 opacity-55"
        aria-hidden="true"
      >
        <path
          d="M60 72 C 130 15, 220 75, 360 12 L 360 72 Z"
          fill="url(#hdrWave)"
        />
        <defs>
          <linearGradient id="hdrWave" x1="60" y1="0" x2="360" y2="72" gradientUnits="userSpaceOnUse">
            <stop offset="0%" stopColor="#A78BFA" stopOpacity="0.06" />
            <stop offset="60%" stopColor="#8B5CF6" stopOpacity="0.22" />
            <stop offset="100%" stopColor="#6366F1" stopOpacity="0.32" />
          </linearGradient>
        </defs>
      </svg>

      <div className="relative flex w-full flex-wrap items-center justify-between gap-3 px-4 py-2.5">
        {/* Brand Logo: Camera + People + Arc Mark matching mockup */}
        <button
          type="button"
          onClick={() => onSelectTab("analyze")}
          className="flex items-center gap-3 text-left focus:outline-none"
        >
          <div className="flex h-10 w-12 shrink-0 items-center justify-center">
            <svg viewBox="0 0 68 54" fill="none" className="h-10 w-12" aria-hidden="true">
              {/* Sweeping outer tracking arc */}
              <path
                d="M7 42 C 9 23, 21 12, 36 10"
                stroke="#1E2952"
                strokeWidth="4.2"
                strokeLinecap="round"
              />
              <path
                d="M14 42 C 16 29, 24 21, 34 19"
                stroke="#6D28D9"
                strokeWidth="2.4"
                strokeLinecap="round"
                opacity="0.7"
              />
              {/* AI Camera */}
              <g transform="rotate(14 38 11)">
                <rect x="26" y="6" width="23" height="10.5" rx="3" fill="#1E2952" />
                <rect x="48" y="8" width="4.5" height="6.5" rx="1.5" fill="#7C3AED" />
                <circle cx="34" cy="11.2" r="2" fill="#A5B4FC" />
              </g>
              {/* 3 People silhouettes */}
              <circle cx="36" cy="31" r="4.3" fill="#1E2952" />
              <path
                d="M28.5 47 C 28.5 41.5, 31.5 38, 36 38 C 40.5 38, 43.5 41.5, 43.5 47 Z"
                fill="#1E2952"
              />
              <circle cx="24.5" cy="34.5" r="3.2" fill="#3B4D85" />
              <path
                d="M19 47 C 19 42.8, 21.3 40, 24.5 40 C 26.2 40, 27.6 40.8, 28.5 42 L 28.5 47 Z"
                fill="#3B4D85"
              />
              <circle cx="47.5" cy="34.5" r="3.2" fill="#3B4D85" />
              <path
                d="M53 47 C 53 42.8, 50.7 40, 47.5 40 C 45.8 40, 44.4 40.8, 43.5 42 L 43.5 47 Z"
                fill="#3B4D85"
              />
              {/* Subtle dashed ground arc */}
              <path
                d="M54 36 C 58 41, 56 46, 48 48"
                stroke="#7C3AED"
                strokeWidth="2"
                strokeLinecap="round"
                opacity="0.75"
              />
            </svg>
          </div>

          <div className="leading-tight">
            <div className="text-xl font-extrabold tracking-tight text-[#1E2952]">
              FlowTrack <span className="text-[#7C3AED]">AI</span>
            </div>
            <p className="text-[11px] font-medium text-slate-500">
              People Detection &amp; Bidirectional Counting
            </p>
          </div>
        </button>

        {/* Center Top Navigation Tabs matching mockup */}
        <nav aria-label="Top navigation" className="hidden items-center gap-1.5 md:flex">
          {TOP_TABS.map((tab) => {
            const Icon = tab.icon;
            const isActive = activeTab === tab.id;
            return (
              <button
                key={tab.id}
                type="button"
                onClick={() => onSelectTab(tab.id)}
                className={`inline-flex items-center gap-1.5 rounded-xl px-3.5 py-2 text-xs font-semibold transition ${
                  isActive
                    ? "bg-gradient-to-r from-[#6D28D9] to-[#8B5CF6] text-white shadow-[0_4px_14px_rgba(124,58,237,0.35)]"
                    : "text-slate-700 hover:bg-indigo-50/80 hover:text-[#6D28D9]"
                }`}
              >
                <Icon className="h-3.5 w-3.5" />
                <span>{tab.label}</span>
              </button>
            );
          })}
        </nav>

        {/* Right Solid Gradient Badges matching mockup */}
        <div className="flex flex-wrap items-center gap-2">
          <div className="inline-flex items-center gap-1.5 rounded-xl bg-gradient-to-r from-[#2563EB] to-[#3B82F6] px-3.5 py-1.5 text-[11px] font-bold text-white shadow-sm">
            <Box className="h-3.5 w-3.5" />
            <span>{health?.model || "YOLO11n"}</span>
          </div>

          <div className="inline-flex items-center gap-1.5 rounded-xl bg-gradient-to-r from-[#0284C7] to-[#2563EB] px-3.5 py-1.5 text-[11px] font-bold text-white shadow-sm">
            <Radar className="h-3.5 w-3.5" />
            <span>{health?.tracker || "ByteTrack"}</span>
          </div>

          <div
            className="inline-flex items-center gap-1.5 rounded-xl bg-gradient-to-r from-[#6D28D9] to-[#7C3AED] px-3.5 py-1.5 text-[11px] font-bold text-white shadow-sm"
            title={health?.hardware_name || "Detecting backend hardware"}
          >
            <Cpu className="h-3.5 w-3.5" />
            <span>{deviceLabel}</span>
          </div>
        </div>
      </div>
    </header>
  );
}
