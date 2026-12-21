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
  Menu,
  Radar,
  Settings,
  Sliders,
  X,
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
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  useEffect(() => {
    const token = getAuthToken();
    setHasToken(Boolean(token));
    if (!token && pathname !== "/" && pathname !== "/login") {
      router.replace("/login");
    }
  }, [pathname, router]);

  useEffect(() => {
    setMobileMenuOpen(false);
  }, [pathname]);

  if (pathname === "/" || pathname === "/login") {
    return <>{children}</>;
  }

  if (hasToken === null || !hasToken) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#0b0f17] px-4 text-sm text-slate-400">
        Loading Autonomous_Job_Agent...
      </div>
    );
  }

  const isNavActive = (href: string) =>
    href === "/dashboard"
      ? pathname === "/dashboard"
      : pathname === href || pathname.startsWith(`${href}/`);

  const handleSignOut = () => {
    setAuthToken(null);
    setMobileMenuOpen(false);
    router.push("/login");
  };

  return (
    <div className="flex min-h-screen bg-[#0b0f17] text-slate-100 overflow-x-clip">
      <aside className="hidden w-64 shrink-0 border-r border-slate-800 bg-[#0e1420] md:flex md:flex-col">
        <div className="flex items-center gap-2.5 border-b border-slate-800 px-5 py-4">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-sky-500/15 text-sky-400">
            <Activity className="h-5 w-5" />
          </div>
          <div>
            <div className="font-semibold tracking-tight text-white">Autonomous_Job_Agent</div>
            <div className="text-xs text-slate-400">Discover &amp; Notify V1</div>
          </div>
        </div>

        <nav className="flex-1 space-y-1 p-3">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = isNavActive(item.href);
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
                <Icon className="h-4 w-4 shrink-0" />
                {item.label}
              </Link>
            );
          })}
        </nav>

        <div className="border-t border-slate-800 p-3">
          <button
            onClick={handleSignOut}
            className="flex w-full items-center gap-3 rounded-lg px-3 py-2 text-sm text-slate-400 hover:bg-slate-800/60 hover:text-rose-300 cursor-pointer"
          >
            <LogOut className="h-4 w-4" />
            Sign Out
          </button>
        </div>
      </aside>

      <div className="flex flex-1 flex-col min-w-0">
        {/* Sticky Mobile Header + Quick Navigation */}
        <header className="sticky top-0 z-40 border-b border-slate-800 bg-[#0e1420]/95 backdrop-blur-md md:hidden">
          <div className="flex items-center justify-between gap-2 px-4 py-3">
            <Link
              href="/dashboard"
              className="flex min-w-0 items-center gap-2 font-semibold text-white"
            >
              <Activity className="h-5 w-5 shrink-0 text-sky-400" />
              <span className="truncate text-sm">Autonomous_Job_Agent</span>
            </Link>
            <div className="flex shrink-0 items-center gap-2">
              <Link
                href="/agent"
                className={cn(
                  "rounded-lg border px-2.5 py-1.5 text-xs font-medium",
                  isNavActive("/agent")
                    ? "border-sky-500/50 bg-sky-500/15 text-sky-300"
                    : "border-slate-700 bg-slate-800/70 text-slate-200"
                )}
              >
                Studio
              </Link>
              <button
                type="button"
                aria-label={mobileMenuOpen ? "Close navigation menu" : "Open navigation menu"}
                aria-expanded={mobileMenuOpen}
                onClick={() => setMobileMenuOpen((v) => !v)}
                className="inline-flex h-9 w-9 items-center justify-center rounded-lg border border-slate-700 bg-slate-800/80 text-slate-200 hover:bg-slate-700 cursor-pointer"
              >
                {mobileMenuOpen ? <X className="h-4 w-4" /> : <Menu className="h-4 w-4" />}
              </button>
            </div>
          </div>

          {/* Horizontal scrollable pill bar for quick thumb navigation */}
          <nav
            aria-label="Quick navigation"
            className="flex gap-1.5 overflow-x-auto border-t border-slate-800/70 px-4 py-2 text-xs"
          >
            {NAV_ITEMS.map((item) => {
              const active = isNavActive(item.href);
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  className={cn(
                    "shrink-0 rounded-full px-3 py-1 font-medium transition",
                    active
                      ? "bg-sky-500/20 text-sky-300 border border-sky-500/40"
                      : "text-slate-400 hover:text-slate-100 border border-transparent"
                  )}
                >
                  {item.label}
                </Link>
              );
            })}
          </nav>
        </header>

        {/* Full Mobile Slide-Over Drawer */}
        {mobileMenuOpen && (
          <div className="fixed inset-0 z-50 flex md:hidden">
            <div
              className="fixed inset-0 bg-black/70 backdrop-blur-xs"
              onClick={() => setMobileMenuOpen(false)}
            />
            <div className="relative z-10 flex h-full w-72 max-w-[82vw] flex-col border-r border-slate-800 bg-[#0e1420] shadow-2xl">
              <div className="flex items-center justify-between border-b border-slate-800 px-4 py-3.5">
                <div className="flex items-center gap-2 font-semibold text-white">
                  <Activity className="h-5 w-5 text-sky-400" />
                  <span className="text-sm">Menu</span>
                </div>
                <button
                  type="button"
                  onClick={() => setMobileMenuOpen(false)}
                  aria-label="Close menu"
                  className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-800 hover:text-white cursor-pointer"
                >
                  <X className="h-4 w-4" />
                </button>
              </div>
              <nav className="flex-1 space-y-1 overflow-y-auto p-3">
                {NAV_ITEMS.map((item) => {
                  const Icon = item.icon;
                  const active = isNavActive(item.href);
                  return (
                    <Link
                      key={item.href}
                      href={item.href}
                      onClick={() => setMobileMenuOpen(false)}
                      className={cn(
                        "flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm transition",
                        active
                          ? "bg-sky-500/15 text-sky-300 font-medium"
                          : "text-slate-300 hover:bg-slate-800/70 hover:text-white"
                      )}
                    >
                      <Icon className="h-4 w-4 shrink-0" />
                      {item.label}
                    </Link>
                  );
                })}
              </nav>
              <div className="border-t border-slate-800 p-3">
                <button
                  type="button"
                  onClick={handleSignOut}
                  className="flex w-full items-center gap-3 rounded-lg px-3 py-2.5 text-sm text-rose-300 hover:bg-rose-500/10 cursor-pointer"
                >
                  <LogOut className="h-4 w-4" />
                  Sign Out
                </button>
              </div>
            </div>
          </div>
        )}

        <main className="flex-1 px-4 py-5 pb-24 sm:p-6 sm:pb-24 lg:p-8 max-w-7xl w-full mx-auto min-w-0">
          {children}
        </main>
      </div>
      <AgentChatDrawer />
    </div>
  );
}
