import { BarChart3, BookOpen, Play, Settings } from "lucide-react";

export type NavTab = "analyze" | "results" | "settings" | "about";

interface SidebarProps {
  activeTab: NavTab;
  hasResults: boolean;
  onSelectTab: (tab: NavTab) => void;
}

const NAV_ITEMS: { id: NavTab; label: string; icon: typeof Play }[] = [
  { id: "analyze", label: "Video Analysis", icon: Play },
  { id: "results", label: "Results", icon: BarChart3 },
  { id: "settings", label: "Settings", icon: Settings },
  { id: "about", label: "Documentation", icon: BookOpen },
];

export function Sidebar({ activeTab, hasResults, onSelectTab }: SidebarProps) {
  return (
    <aside className="relative flex w-full shrink-0 flex-row gap-1.5 overflow-x-auto bg-gradient-to-b from-[#162044] via-[#1A295C] to-[#111C40] px-3 py-2.5 text-white lg:w-48 lg:flex-col lg:justify-between lg:overflow-hidden lg:p-3.5">
      <nav aria-label="Sidebar navigation" className="relative z-10 flex w-full flex-row gap-1.5 lg:flex-col">
        {NAV_ITEMS.map((item) => {
          const Icon = item.icon;
          const isActive = activeTab === item.id;
          return (
            <button
              key={item.id}
              type="button"
              onClick={() => onSelectTab(item.id)}
              className={`group flex shrink-0 items-center justify-between gap-2 rounded-xl px-3 py-2.5 text-left text-xs font-semibold transition-all lg:w-full ${
                isActive
                  ? "bg-gradient-to-r from-[#6366F1] via-[#7C3AED] to-[#8B5CF6] text-white shadow-[0_6px_18px_rgba(124,58,237,0.45)]"
                  : "text-slate-200/85 hover:bg-white/10 hover:text-white"
              }`}
            >
              <span className="flex items-center gap-2.5">
                <span
                  className={`flex h-6 w-6 shrink-0 items-center justify-center rounded-lg ${
                    isActive
                      ? "bg-white/20 text-white"
                      : "text-indigo-200/80 group-hover:text-white"
                  }`}
                >
                  <Icon className="h-3.5 w-3.5" />
                </span>
                <span className="truncate">{item.label}</span>
              </span>
              {item.id === "results" && hasResults && (
                <span className="h-2 w-2 shrink-0 rounded-full bg-emerald-400 shadow-[0_0_8px_rgba(52,211,153,0.9)]" />
              )}
            </button>
          );
        })}
      </nav>

      {/* Glowing cyber wave + walking silhouettes artwork matching reference mockup */}
      <div className="pointer-events-none relative -mx-3.5 -mb-3.5 mt-6 hidden h-64 overflow-hidden lg:block">
        <svg
          viewBox="0 0 192 260"
          fill="none"
          className="h-full w-full"
          preserveAspectRatio="xMidYMax slice"
          aria-hidden="true"
        >
          <defs>
            <linearGradient id="sbWave1" x1="0" y1="60" x2="192" y2="160" gradientUnits="userSpaceOnUse">
              <stop offset="0%" stopColor="#A855F7" stopOpacity="0.9" />
              <stop offset="45%" stopColor="#38BDF8" stopOpacity="0.85" />
              <stop offset="100%" stopColor="#22D3EE" stopOpacity="0.4" />
            </linearGradient>
            <linearGradient id="sbGlow" x1="96" y1="90" x2="96" y2="260" gradientUnits="userSpaceOnUse">
              <stop offset="0%" stopColor="#38BDF8" stopOpacity="0.28" />
              <stop offset="55%" stopColor="#6366F1" stopOpacity="0.18" />
              <stop offset="100%" stopColor="#0F172A" stopOpacity="0.85" />
            </linearGradient>
            <linearGradient id="floorLight" x1="96" y1="150" x2="96" y2="260" gradientUnits="userSpaceOnUse">
              <stop offset="0%" stopColor="#E0F2FE" stopOpacity="0.65" />
              <stop offset="100%" stopColor="#1E3A8A" stopOpacity="0.1" />
            </linearGradient>
          </defs>

          {/* Soft ambient backdrop glow */}
          <rect x="0" y="90" width="192" height="170" fill="url(#sbGlow)" />

          {/* Flowing light wave ribbons */}
          <path d="M-10 155 C 40 70, 115 110, 202 32" stroke="url(#sbWave1)" strokeWidth="2.8" />
          <path d="M-10 165 C 45 84, 120 120, 202 44" stroke="url(#sbWave1)" strokeWidth="1.8" opacity="0.8" />
          <path d="M-10 175 C 50 98, 125 130, 202 56" stroke="url(#sbWave1)" strokeWidth="1.3" opacity="0.6" />
          <path d="M-10 185 C 55 112, 130 140, 202 68" stroke="url(#sbWave1)" strokeWidth="1" opacity="0.45" />

          {/* Perspective glowing corridor floor */}
          <path d="M0 168 L192 168 L192 260 L0 260 Z" fill="url(#floorLight)" opacity="0.45" />

          {/* Walking silhouettes */}
          {/* Left smaller figure */}
          <g fill="#1E3268" opacity="0.85">
            <circle cx="38" cy="176" r="5.5" />
            <path d="M29 188 C29 183 33 182 38 182 C43 182 47 183 47 188 L45 215 L42 238 L38 238 L37 216 L34 238 L30 238 L31 215 Z" />
          </g>
          {/* Right smaller figure */}
          <g fill="#1E3268" opacity="0.85">
            <circle cx="154" cy="175" r="5.5" />
            <path d="M145 187 C145 182 149 181 154 181 C159 181 163 182 163 187 L161 214 L158 238 L154 238 L153 215 L150 238 L146 238 L147 214 Z" />
          </g>
          {/* Center hero silhouette */}
          <g fill="#13214B">
            <circle cx="96" cy="158" r="8" />
            <path d="M81 176 C81 168 87 167 96 167 C105 167 111 168 111 176 L108 212 L104 252 L98 252 L96 216 L94 252 L88 252 L84 212 Z" />
          </g>
        </svg>
      </div>
    </aside>
  );
}
