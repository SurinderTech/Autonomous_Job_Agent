"use client";

import { useState } from "react";
import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Bot,
  CheckCircle2,
  Chrome,
  ExternalLink,
  MessageSquare,
  Send,
  Sparkles,
  Wrench,
  X,
  Zap,
} from "lucide-react";
import { AgentChatResponse, apiFetch, PlaywrightDiagnostics } from "@/lib/api";
import { Badge, Button, Input } from "@/components/ui";

interface ChatMessage {
  id: string;
  role: "user" | "agent";
  text: string;
  data?: AgentChatResponse;
}

const QUICK_COMMANDS = [
  "Start auto apply mode for jobs above 70%",
  "Find Python FastAPI remote jobs",
  "Scan my resume ATS score",
  "Check Playwright browser status",
  "Sync all free job sources",
];

export function AgentChatDrawer() {
  const qc = useQueryClient();
  const [open, setOpen] = useState(false);
  const [autoApplyMode, setAutoApplyMode] = useState(true);
  const [input, setInput] = useState("");
  const [messages, setMessages] = useState<ChatMessage[]>([
    {
      id: "welcome",
      role: "agent",
      text:
        "I am your universal Autonomous Job Agent. Tell me what to do in plain English — find jobs, sync ATS boards, scan your resume, inspect any job URL, email HR, check Playwright, or run Auto-Apply Mode (>70% match on your resume roles).",
    },
  ]);

  const { data: pwStatus } = useQuery({
    queryKey: ["playwright-status"],
    queryFn: () => apiFetch<PlaywrightDiagnostics>("/agent/playwright-status"),
    enabled: open,
  });

  const chatMutation = useMutation({
    mutationFn: ({ prompt, autoMode }: { prompt: string; autoMode: boolean }) =>
      apiFetch<AgentChatResponse>("/agent/chat", {
        method: "POST",
        body: JSON.stringify({ message: prompt, auto_apply_mode: autoMode }),
      }),
    onSuccess: (res) => {
      setMessages((prev) => [
        ...prev,
        {
          id: `${Date.now()}-agent`,
          role: "agent",
          text: res.reply,
          data: res,
        },
      ]);
      qc.invalidateQueries({ queryKey: ["dashboard"] });
      qc.invalidateQueries({ queryKey: ["jobs"] });
      qc.invalidateQueries({ queryKey: ["sources"] });
      qc.invalidateQueries({ queryKey: ["sources-overview"] });
      qc.invalidateQueries({ queryKey: ["agent-history"] });
      qc.invalidateQueries({ queryKey: ["applications"] });
      qc.invalidateQueries({ queryKey: ["playwright-status"] });
    },
    onError: (err: Error) => {
      setMessages((prev) => [
        ...prev,
        {
          id: `${Date.now()}-err`,
          role: "agent",
          text: `Error: ${err.message}`,
        },
      ]);
    },
  });

  function sendPrompt(rawText?: string, forceAutoApply?: boolean) {
    const prompt = (rawText ?? input).trim();
    if (!prompt || chatMutation.isPending) return;
    if (!rawText) setInput("");
    setMessages((prev) => [
      ...prev,
      { id: `${Date.now()}-user`, role: "user", text: prompt },
    ]);
    chatMutation.mutate({
      prompt,
      autoMode: forceAutoApply ?? false,
    });
  }

  return (
    <>
      {/* Persistent bottom-right launcher */}
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        className="fixed bottom-4 right-4 sm:bottom-5 sm:right-5 z-50 flex items-center gap-2 rounded-full bg-gradient-to-r from-violet-600 to-sky-600 px-3.5 py-2.5 sm:px-4 sm:py-3 text-xs font-semibold text-white shadow-xl shadow-violet-950/50 hover:from-violet-500 hover:to-sky-500 cursor-pointer"
      >
        <MessageSquare className="h-4 w-4 shrink-0" />
        <span className="sm:hidden">Agent Chat</span>
        <span className="hidden sm:inline">Agent Command Chat</span>
        {autoApplyMode && (
          <span className="rounded-full bg-emerald-400/20 px-2 py-0.5 text-[10px] text-emerald-200 border border-emerald-400/40">
            70%+ Auto
          </span>
        )}
      </button>

      {open && (
        <div className="fixed inset-x-3 bottom-[4.5rem] top-16 z-50 flex flex-col overflow-hidden rounded-2xl border border-slate-700/80 bg-[#0b0f17] shadow-2xl shadow-black/70 sm:inset-x-auto sm:top-auto sm:bottom-20 sm:right-5 sm:h-[min(560px,calc(100dvh-7rem))] sm:w-[calc(100vw-2.5rem)] sm:max-w-md">
          {/* Header */}
          <div className="border-b border-slate-800 bg-[#0e1420] px-4 py-3">
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-violet-500/20 text-violet-300">
                  <Bot className="h-4 w-4" />
                </div>
                <div>
                  <div className="text-sm font-semibold text-white">Universal Agent Chat</div>
                  <div className="text-[11px] text-slate-400">
                    Executes real searches, ATS scans, HR emails &amp; Playwright
                  </div>
                </div>
              </div>
              <button
                type="button"
                onClick={() => setOpen(false)}
                className="rounded-lg p-1 text-slate-400 hover:bg-slate-800 hover:text-white cursor-pointer"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            {/* Auto-Apply Mode + Playwright Health Bar */}
            <div className="mt-2.5 flex flex-wrap items-center justify-between gap-2 text-[11px]">
              <button
                type="button"
                onClick={() => {
                  const next = !autoApplyMode;
                  setAutoApplyMode(next);
                  if (next) {
                    sendPrompt(
                      "Auto-apply mode enabled: apply to jobs >= 70% matching roles listed on my resume",
                      true
                    );
                  }
                }}
                disabled={chatMutation.isPending}
                className={`inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1 font-medium cursor-pointer transition ${
                  autoApplyMode
                    ? "border-emerald-500/40 bg-emerald-500/15 text-emerald-300"
                    : "border-slate-700 bg-slate-800/60 text-slate-300 hover:border-violet-500"
                }`}
              >
                <Zap className="h-3 w-3" />
                {autoApplyMode ? "Auto-Apply Mode (>70% Resume Roles)" : "Enable Auto-Apply Mode"}
              </button>

              {pwStatus && (
                <Link
                  href="/settings"
                  className={`inline-flex items-center gap-1 rounded-full border px-2 py-0.5 ${
                    pwStatus.ready
                      ? "border-sky-500/30 bg-sky-500/10 text-sky-300"
                      : "border-amber-500/30 bg-amber-500/10 text-amber-300"
                  }`}
                  title={pwStatus.message}
                >
                  <Chrome className="h-3 w-3" />
                  {pwStatus.ready ? pwStatus.mode.replace("_", " ") : "Browser setup"}
                </Link>
              )}
            </div>
          </div>

          {/* Messages */}
          <div className="flex-1 space-y-3 overflow-y-auto p-4 text-xs">
            {messages.map((m) => (
              <div
                key={m.id}
                className={`flex flex-col ${m.role === "user" ? "items-end" : "items-start"}`}
              >
                <div
                  className={`max-w-[90%] rounded-xl px-3.5 py-2.5 whitespace-pre-wrap break-words leading-relaxed ${
                    m.role === "user"
                      ? "bg-violet-600 text-white"
                      : "border border-slate-800 bg-[#0e1420] text-slate-200"
                  }`}
                >
                  {m.text}
                </div>

                {m.data && (
                  <div className="mt-2 w-[92%] space-y-2 min-w-0">
                    {m.data.actions_taken.length > 0 && (
                      <div className="flex flex-wrap gap-1.5">
                        {m.data.actions_taken.map((act, i) => (
                          <Badge
                            key={i}
                            className={
                              act.status === "done"
                                ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-300"
                                : act.status === "failed"
                                  ? "border-rose-500/30 bg-rose-500/10 text-rose-300"
                                  : "border-amber-500/30 bg-amber-500/10 text-amber-300"
                            }
                          >
                            <Wrench className="mr-1 h-2.5 w-2.5" />
                            {act.tool}: {act.detail}
                          </Badge>
                        ))}
                      </div>
                    )}

                    {m.data.cards.length > 0 && (
                      <div className="space-y-1.5">
                        {m.data.cards.map((c, idx) => (
                          <div
                            key={idx}
                            className="rounded-lg border border-slate-800 bg-[#0e1420] p-2.5 text-[11px]"
                          >
                            <div className="flex items-center justify-between gap-2">
                              <span className="font-semibold text-white">{c.title}</span>
                              {typeof c.score === "number" && (
                                <Badge className="border-sky-500/30 bg-sky-500/10 text-sky-300">
                                  {Math.round(c.score)}%
                                </Badge>
                              )}
                            </div>
                            <div className="text-slate-400">{c.company}</div>
                            {(c.email_status || c.form_status) && (
                              <div className="mt-1 flex gap-2 text-[10px] text-slate-300">
                                {c.email_status && <span>Email: {c.email_status}</span>}
                                {c.form_status && <span>Form: {c.form_status}</span>}
                              </div>
                            )}
                            {c.url && (
                              <a
                                href={c.url}
                                target="_blank"
                                rel="noreferrer"
                                className="mt-1 inline-flex items-center gap-1 text-sky-400 hover:underline"
                              >
                                Open link <ExternalLink className="h-2.5 w-2.5" />
                              </a>
                            )}
                          </div>
                        ))}
                      </div>
                    )}

                    {m.data.suggested_links.length > 0 && (
                      <div className="flex flex-wrap gap-1.5">
                        {m.data.suggested_links.map((lnk) => (
                          <Link
                            key={lnk.href}
                            href={lnk.href}
                            onClick={() => setOpen(false)}
                            className="inline-flex items-center gap-1 rounded-md border border-slate-700 bg-slate-900 px-2.5 py-1 text-[11px] font-medium text-sky-300 hover:border-sky-500"
                          >
                            <CheckCircle2 className="h-3 w-3" />
                            {lnk.label}
                          </Link>
                        ))}
                      </div>
                    )}
                  </div>
                )}
              </div>
            ))}

            {chatMutation.isPending && (
              <div className="flex items-center gap-2 text-xs text-violet-300">
                <Sparkles className="h-3.5 w-3.5 animate-spin" />
                Agent is executing tools...
              </div>
            )}
          </div>

          {/* Quick Command Chips */}
          <div className="flex gap-1.5 overflow-x-auto border-t border-slate-800/80 bg-[#0d121c] px-3 py-2">
            {QUICK_COMMANDS.map((cmd) => (
              <button
                key={cmd}
                type="button"
                onClick={() => sendPrompt(cmd)}
                disabled={chatMutation.isPending}
                className="shrink-0 rounded-full border border-slate-700 bg-slate-900 px-2.5 py-1 text-[11px] text-slate-300 hover:border-violet-500 hover:text-white cursor-pointer"
              >
                {cmd}
              </button>
            ))}
          </div>

          {/* Input Bar */}
          <form
            onSubmit={(e) => {
              e.preventDefault();
              sendPrompt();
            }}
            className="flex items-center gap-2 border-t border-slate-800 bg-[#0e1420] p-3"
          >
            <Input
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Tell the agent what to do..."
              className="text-xs"
            />
            <Button
              type="submit"
              disabled={!input.trim() || chatMutation.isPending}
              className="shrink-0 bg-violet-600 hover:bg-violet-500"
            >
              <Send className="h-3.5 w-3.5" />
            </Button>
          </form>
        </div>
      )}
    </>
  );
}
