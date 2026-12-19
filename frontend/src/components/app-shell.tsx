"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  Activity,
  Bell,
  Bookmark,
  Bot,
  Briefcase,
  CheckSquare,
  FileText,
  LayoutDashboard,
  LogOut,
  Radar,
  Settings,
  Sliders,
} from "lucide-react";
import { useEffect, useState } from "react";
import { AgentChatDrawer } from "@/components/agent-chat-drawer";
import { getAuthToken, setAuthToken } from "@/lib/api";
import { cn } from "@/lib/utils";

const NAV_ITEMS = [
  { href: "/dashboard", label: "Command Center", icon: LayoutDashboard },
  { href: "/agent", label: "Agent Studio", icon: Bot },
  { href: "/profile", label: "Resume & ATS", icon: FileText },
  { href: "/jobs", label: "Discover Jobs", icon: Briefcase },
  { href: "/preferences", label: "Preferences", icon: Sliders },
  { href: "/sources", label: "Sources", icon: Radar },
  { href: "/saved", label: "Saved Jobs", icon: Bookmark },
  { href: "/applications", label: "Applications", icon: CheckSquare },
  { href: "/notifications", label: "Notifications", icon: Bell },
  { href: "/settings", label: "Settings & Keys", icon: Settings },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const [hasToken, setHasToken] = useState<boolean | null>(null);

  useEffect(() => {
    const token = getAuthToken();
    setHasToken(Boolean(token));
    if (!token && pathname !== "/" && pathname !== "/login") {
      router.replace("/login");
    }
  }, [pathname, router]);

  if (pathname === "/" || pathname === "/login") {
    return <>{children}</>;
  }

  if (hasToken === null || !hasToken) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#0b0f17] text-slate-400">
        Loading Autonomous_Job_Agent...
      </div>
    );
  }

  return (
    <div className="flex min-h-screen bg-[#0b0f17] text-slate-100">
      <aside className="hidden w-64 shrink-0 border-r border-slate-800 bg-[#0e1420] md:flex md:flex-col">
        <div className="flex items-center gap-2.5 border-b border-slate-800 px-5 py-4">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-sky-500/15 text-sky-400">
            <Activity className="h-5 w-5" />
          </div>
          <div>
            <div className="font-semibold tracking-tight text-white">Autonomous_Job_Agent</div>
            <div className="text-xs text-slate-400">Discover & Notify V1</div>
          </div>
        </div>

        <nav className="flex-1 space-y-1 p-3">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active =
              item.href === "/dashboard"
                ? pathname === "/dashboard"
                : pathname === item.href || pathname.startsWith(`${item.href}/`);
            return (
              <Link
                key={item.href}
                href={item.href}
                className={cn(
                  "flex items-center gap-3 rounded-lg px-3 py-2 text-sm transition",
                  active
                    ? "bg-sky-500/15 text-sky-300 font-medium"
                    : "text-slate-400 hover:bg-slate-800/60 hover:text-slate-100"
                )}
              >
                <Icon className="h-4 w-4" />
                {item.label}
              </Link>
            );
          })}
        </nav>

        <div className="border-t border-slate-800 p-3">
          <button
            onClick={() => {
              setAuthToken(null);
              router.push("/login");
            }}
            className="flex w-full items-center gap-3 rounded-lg px-3 py-2 text-sm text-slate-400 hover:bg-slate-800/60 hover:text-rose-300 cursor-pointer"
          >
            <LogOut className="h-4 w-4" />
            Sign Out
          </button>
        </div>
      </aside>

      <div className="flex flex-1 flex-col min-w-0">
        <header className="flex items-center justify-between border-b border-slate-800 bg-[#0e1420]/80 px-6 py-3 md:hidden">
          <Link href="/dashboard" className="flex items-center gap-2 font-semibold text-white">
            <Activity className="h-5 w-5 text-sky-400" />
            Autonomous_Job_Agent
          </Link>
          <div className="flex gap-3 text-xs text-slate-300">
            <Link href="/agent">Agent</Link>
            <Link href="/profile">ATS</Link>
            <Link href="/jobs">Jobs</Link>
            <Link href="/settings">Keys</Link>
          </div>
        </header>
        <main className="flex-1 p-6 lg:p-8 max-w-7xl w-full mx-auto">{children}</main>
      </div>
      <AgentChatDrawer />
    </div>
  );
}
