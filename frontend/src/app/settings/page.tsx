"use client";

import { useQuery } from "@tanstack/react-query";
import { apiFetch } from "@/lib/api";
import { Badge, Card } from "@/components/ui";

interface UserMe {
  id: string;
  email: string;
  full_name: string;
  role: string;
  is_active: boolean;
  created_at: string;
}

export default function SettingsPage() {
  const { data: user } = useQuery({
    queryKey: ["me"],
    queryFn: () => apiFetch<UserMe>("/auth/me"),
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-white">Account & Security Settings</h1>
        <p className="text-sm text-slate-400">
          Review your account session, security controls, and backend connectivity.
        </p>
      </div>

      <Card className="space-y-3 max-w-xl">
        <h2 className="text-sm font-semibold text-white">Signed-In Account</h2>
        {user ? (
          <div className="space-y-2 text-sm">
            <div className="flex justify-between">
              <span className="text-slate-400">Name</span>
              <span className="text-white">{user.full_name || "—"}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-slate-400">Email</span>
              <span className="text-white">{user.email}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-slate-400">Role</span>
              <Badge>{user.role}</Badge>
            </div>
          </div>
        ) : (
          <div className="text-xs text-slate-400">Loading account info...</div>
        )}
      </Card>

      <Card className="space-y-2 max-w-xl text-xs text-slate-300">
        <h2 className="text-sm font-semibold text-white">Security Posture (V1)</h2>
        <p>• All protected API routes verify JWT bearer authentication.</p>
        <p>• External crawler URLs and domains are validated against SSRF rules.</p>
        <p>• Untrusted job descriptions are sanitized and isolated from LLM system instructions.</p>
        <p>• Provider secrets and database credentials remain server-side only.</p>
      </Card>
    </div>
  );
}
