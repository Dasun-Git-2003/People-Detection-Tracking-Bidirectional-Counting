import { useEffect, useState } from "react";
import { Navbar } from "./components/layout/Navbar";
import type { NavTab } from "./components/layout/Sidebar";
import { Dashboard } from "./pages/Dashboard";
import { fetchHealth } from "./services/api";
import type { HealthInfo } from "./types";

export default function App() {
  const [health, setHealth] = useState<HealthInfo | null>(null);
  const [activeTab, setActiveTab] = useState<NavTab>("analyze");

  useEffect(() => {
    let active = true;
    fetchHealth()
      .then((info) => {
        if (active) setHealth(info);
      })
      .catch(() => {
        // Navbar gracefully falls back when backend is unreachable
      });
    return () => {
      active = false;
    };
  }, []);

  return (
    <div className="flowtrack-bg flex min-h-screen w-full flex-col overflow-x-hidden text-slate-900">
      <Navbar health={health} activeTab={activeTab} onSelectTab={setActiveTab} />
      <Dashboard
        health={health}
        activeTab={activeTab}
        onSelectTab={setActiveTab}
      />
    </div>
  );
}
