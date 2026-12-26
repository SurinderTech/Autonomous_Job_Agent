"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  Activity,
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  Eye,
  EyeOff,
  KeyRound,
  Mail,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import { API_BASE, ApiError, apiFetch, getEffectiveApiBase, setAuthToken } from "@/lib/api";
import { AgentBackgroundScene } from "@/components/auth/agent-background-scene";

type AuthMode = "login" | "register" | "verify" | "forgot" | "reset";

interface AuthTokenResult {
  access_token: string;
  is_verified?: boolean;
  verification_email_sent?: boolean;
}

interface MessageResult {
  message: string;
  email_sent?: boolean;
  verified?: boolean;
  access_token?: string | null;
}

export default function LoginPage() {
  const router = useRouter();
  const [mode, setMode] = useState<AuthMode>("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [fullName, setFullName] = useState("");
  const [code, setCode] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [hasToken, setHasToken] = useState(false);
  const [googleAuthBase, setGoogleAuthBase] = useState(API_BASE);

  useEffect(() => {
    setGoogleAuthBase(getEffectiveApiBase());
    if (typeof window === "undefined") return;

    const hash = window.location.hash || "";
    if (hash.startsWith("#google_token=")) {
      const googleToken = decodeURIComponent(hash.slice("#google_token=".length));
      if (googleToken) {
        setAuthToken(googleToken);
        window.history.replaceState(null, "", window.location.pathname);
        router.push("/dashboard");
        return;
      }
    }

    const params = new URLSearchParams(window.location.search);
    const paramMode = params.get("mode");
    const action = params.get("action");
    const qEmail = params.get("email");
    const qCode = params.get("code");
    const qError = params.get("error");

    if (qEmail) setEmail(qEmail);
    if (qCode) setCode(qCode);

    if (qError === "google_not_configured") {
      setError(
        "Google Sign-In is not configured yet. Add GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET in .env (redirect URI: http://localhost:8000/api/v1/auth/google/callback)."
      );
    } else if (qError) {
      setError(`Google sign-in could not complete (${qError.replace(/_/g, " ")}).`);
    }

    if (action === "verify") {
      setMode("verify");
      if (qEmail && qCode && qCode.length === 6) {
        void handleVerifyCode(qEmail, qCode);
      }
    } else if (action === "reset") {
      setMode("reset");
    } else if (paramMode === "register") {
      setMode("register");
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleVerifyCode = async (targetEmail: string, targetCode: string) => {
    setError(null);
    setNotice(null);
    setBusy(true);
    try {
      const res = await apiFetch<MessageResult>("/auth/verify-email", {
        method: "POST",
        body: JSON.stringify({ email: targetEmail.trim(), code: targetCode.trim() }),
      });
      if (res.access_token) {
        setAuthToken(res.access_token);
        setHasToken(true);
        setNotice(res.message || "Email verified successfully. Opening workspace...");
        router.push("/dashboard");
        return;
      }
      setNotice(res.message || "Email verified successfully. You can now sign in.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Email verification failed");
    } finally {
      setBusy(false);
    }
  };

  const handleLoginOrRegister = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setNotice(null);
    if (!email.trim() || !password) {
      setError("Please enter your email and password.");
      return;
    }
    if (mode === "register" && password.length < 8) {
      setError("Password must be at least 8 characters.");
      return;
    }

    setBusy(true);
    try {
      const endpoint = mode === "login" ? "/auth/login" : "/auth/register";
      const payload =
        mode === "login"
          ? { email: email.trim(), password }
          : { email: email.trim(), password, full_name: fullName.trim() };

      const res = await apiFetch<AuthTokenResult>(endpoint, {
        method: "POST",
        body: JSON.stringify(payload),
      });

      if (mode === "register") {
        if (res.is_verified && res.access_token) {
          setAuthToken(res.access_token);
          setHasToken(true);
          router.push("/dashboard");
          return;
        }
        setAuthToken(null);
        setHasToken(false);
        setCode("");
        setMode("verify");
        setNotice(
          res.verification_email_sent
            ? `Account created! Enter the 6-digit verification code sent via Brevo to ${email.trim()}.`
            : "Account created! Verify your email with your 6-digit code before signing in."
        );
      } else {
        setAuthToken(res.access_token);
        setHasToken(true);
        router.push("/dashboard");
      }
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Authentication failed";
      if (err instanceof ApiError && err.status === 403 && /verif/i.test(msg)) {
        setAuthToken(null);
        setHasToken(false);
        setCode("");
        setMode("verify");
        setNotice(msg);
      } else {
        setError(msg);
      }
    } finally {
      setBusy(false);
    }
  };

  const handleVerifySubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (code.trim().length !== 6) {
      setError("Enter the 6-digit verification code from your email.");
      return;
    }
    await handleVerifyCode(email, code);
  };

  const handleResendVerification = async () => {
    setError(null);
    setNotice(null);
    if (!email.trim()) {
      setError("Enter your email address first.");
      return;
    }
    setBusy(true);
    try {
      const res = await apiFetch<MessageResult>("/auth/resend-verification", {
        method: "POST",
        body: JSON.stringify({ email: email.trim() }),
      });
      setNotice(res.message);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not resend verification code");
    } finally {
      setBusy(false);
    }
  };

  const handleForgotSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setNotice(null);
    if (!email.trim()) {
      setError("Enter your registered email address.");
      return;
    }
    setBusy(true);
    try {
      const res = await apiFetch<MessageResult>("/auth/forgot-password", {
        method: "POST",
        body: JSON.stringify({ email: email.trim() }),
      });
      setNotice(res.message);
      setCode("");
      setMode("reset");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not send password reset email");
    } finally {
      setBusy(false);
    }
  };

  const handleResetSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setNotice(null);
    if (!email.trim() || code.trim().length !== 6 || newPassword.length < 8) {
      setError("Provide your email, 6-digit reset code, and an 8+ character password.");
      return;
    }
    setBusy(true);
    try {
      const res = await apiFetch<MessageResult>("/auth/reset-password", {
        method: "POST",
        body: JSON.stringify({
          email: email.trim(),
          code: code.trim(),
          new_password: newPassword,
        }),
      });
      setNotice(res.message);
      setPassword("");
      setNewPassword("");
      setCode("");
      setMode("login");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Password reset failed");
    } finally {
      setBusy(false);
    }
  };

  const passwordStrength =
    password.length >= 12 ? 3 : password.length >= 8 ? 2 : password.length > 0 ? 1 : 0;

  return (
    <div className="relative flex min-h-screen items-center justify-center px-4 py-10 text-slate-100">
      <AgentBackgroundScene />

      <div className="relative z-10 w-full max-w-md space-y-4">
        <div className="flex items-center justify-between px-1">
          <Link
            href="/"
            className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-300 transition hover:text-white"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            Back to Home
          </Link>
          <span className="inline-flex items-center gap-1.5 rounded-full border border-white/10 bg-white/5 px-3 py-1 text-[11px] font-medium text-slate-300 backdrop-blur">
            <span className="h-1.5 w-1.5 rounded-full bg-emerald-400 animate-pulse" />
            Agent active in background
          </span>
        </div>

        {/* Frosted Glass Auth Card */}
        <div className="rounded-2xl sm:rounded-3xl border border-white/15 bg-[#0d1424]/88 p-5 shadow-2xl shadow-violet-950/50 backdrop-blur-2xl sm:p-8">
          {/* Header */}
          <div className="flex items-center gap-3.5">
            <div className="flex h-11 w-11 items-center justify-center rounded-2xl bg-gradient-to-br from-violet-600 to-sky-500 text-white shadow-lg shadow-violet-600/30">
              <Activity className="h-6 w-6" />
            </div>
            <div>
              <h1 className="text-xl font-bold tracking-tight text-white">
                Autonomous_Job_Agent
              </h1>
              <p className="text-xs text-slate-400">
                {mode === "login" && "Sign in to your autonomous job discovery workspace"}
                {mode === "register" && "Create your account · Brevo email verification included"}
                {mode === "verify" && "Verify your email with the 6-digit Brevo code"}
                {mode === "forgot" && "Recover your password via Brevo email"}
                {mode === "reset" && "Enter your 6-digit reset code & new password"}
              </p>
            </div>
          </div>

          {/* Segmented Mode Switcher for Sign In / Sign Up */}
          {(mode === "login" || mode === "register") && (
            <div className="mt-6 grid grid-cols-2 rounded-xl border border-white/10 bg-[#070b14]/80 p-1">
              <button
                type="button"
                onClick={() => {
                  setMode("login");
                  setError(null);
                  setNotice(null);
                }}
                className={`rounded-lg py-2 text-xs font-semibold transition cursor-pointer ${
                  mode === "login"
                    ? "bg-gradient-to-r from-violet-600 to-purple-600 text-white shadow-sm"
                    : "text-slate-400 hover:text-white"
                }`}
              >
                Sign In
              </button>
              <button
                type="button"
                onClick={() => {
                  setMode("register");
                  setError(null);
                  setNotice(null);
                }}
                className={`rounded-lg py-2 text-xs font-semibold transition cursor-pointer ${
                  mode === "register"
                    ? "bg-gradient-to-r from-violet-600 to-purple-600 text-white shadow-sm"
                    : "text-slate-400 hover:text-white"
                }`}
              >
                Create Account
              </button>
            </div>
          )}

          {/* Alerts */}
          {error && (
            <div className="mt-4 rounded-xl border border-rose-500/35 bg-rose-500/10 px-3.5 py-2.5 text-xs text-rose-200">
              {error}
            </div>
          )}
          {notice && (
            <div className="mt-4 flex items-start gap-2 rounded-xl border border-emerald-500/35 bg-emerald-500/10 px-3.5 py-2.5 text-xs text-emerald-200">
              <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-400 mt-0.5" />
              <span>{notice}</span>
            </div>
          )}

          {/* LOGIN & REGISTER FORM */}
          {(mode === "login" || mode === "register") && (
            <form onSubmit={handleLoginOrRegister} className="mt-5 space-y-4">
              <a
                href={`${googleAuthBase}/auth/google/login?mode=${mode}`}
                className="flex w-full items-center justify-center gap-2.5 rounded-xl border border-white/15 bg-white px-4 py-2.5 text-sm font-semibold text-slate-900 shadow-sm transition hover:bg-slate-100"
              >
                <svg className="h-4 w-4 shrink-0" viewBox="0 0 24 24" aria-hidden="true">
                  <path
                    fill="#4285F4"
                    d="M23.49 12.27c0-.79-.07-1.54-.2-2.27H12v4.3h6.45a5.52 5.52 0 0 1-2.39 3.62v3.01h3.87c2.26-2.08 3.56-5.15 3.56-8.66Z"
                  />
                  <path
                    fill="#34A853"
                    d="M12 24c3.24 0 5.95-1.07 7.93-2.91l-3.87-3.01c-1.07.72-2.45 1.15-4.06 1.15-3.12 0-5.77-2.11-6.72-4.96H1.28v3.11A12 12 0 0 0 12 24Z"
                  />
                  <path
                    fill="#FBBC05"
                    d="M5.28 14.27A7.2 7.2 0 0 1 4.9 12c0-.79.14-1.56.38-2.27V6.62H1.28A12 12 0 0 0 0 12c0 1.94.46 3.77 1.28 5.38l4-3.11Z"
                  />
                  <path
                    fill="#EA4335"
                    d="M12 4.77c1.76 0 3.34.61 4.58 1.8l3.43-3.43C17.95 1.19 15.24 0 12 0A12 12 0 0 0 1.28 6.62l4 3.11c.95-2.85 3.6-4.96 6.72-4.96Z"
                  />
                </svg>
                {mode === "login" ? "Sign in with Google" : "Sign up with Google"}
              </a>

              <div className="relative flex items-center py-0.5">
                <div className="flex-grow border-t border-white/10" />
                <span className="mx-3 shrink text-[11px] uppercase tracking-wider text-slate-500">
                  or with email
                </span>
                <div className="flex-grow border-t border-white/10" />
              </div>

              {mode === "register" && (
                <div>
                  <label className="mb-1.5 block text-xs font-medium text-slate-300">
                    Full Name
                  </label>
                  <input
                    type="text"
                    value={fullName}
                    onChange={(e) => setFullName(e.target.value)}
                    placeholder="Surinder Kumar"
                    className="w-full rounded-xl border border-white/10 bg-[#070b14]/90 px-3.5 py-2.5 text-sm text-white placeholder:text-slate-500 focus:border-violet-500 focus:outline-none"
                  />
                </div>
              )}

              <div>
                <label className="mb-1.5 block text-xs font-medium text-slate-300">
                  Email Address
                </label>
                <div className="relative">
                  <Mail className="pointer-events-none absolute left-3.5 top-3 h-4 w-4 text-slate-500" />
                  <input
                    type="email"
                    required
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="you@example.com"
                    className="w-full rounded-xl border border-white/10 bg-[#070b14]/90 pl-10 pr-3.5 py-2.5 text-sm text-white placeholder:text-slate-500 focus:border-violet-500 focus:outline-none"
                  />
                </div>
              </div>

              <div>
                <div className="mb-1.5 flex items-center justify-between">
                  <label className="text-xs font-medium text-slate-300">Password</label>
                  {mode === "login" && (
                    <button
                      type="button"
                      onClick={() => {
                        setMode("forgot");
                        setError(null);
                        setNotice(null);
                      }}
                      className="text-xs font-medium text-violet-400 hover:text-violet-300 hover:underline cursor-pointer"
                    >
                      Forgot password?
                    </button>
                  )}
                </div>
                <div className="relative">
                  <KeyRound className="pointer-events-none absolute left-3.5 top-3 h-4 w-4 text-slate-500" />
                  <input
                    type={showPassword ? "text" : "password"}
                    required
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder="••••••••"
                    className="w-full rounded-xl border border-white/10 bg-[#070b14]/90 pl-10 pr-10 py-2.5 text-sm text-white placeholder:text-slate-500 focus:border-violet-500 focus:outline-none"
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword((s) => !s)}
                    aria-label={showPassword ? "Hide password" : "Show password"}
                    className="absolute right-3 top-2.5 text-slate-400 hover:text-slate-200 cursor-pointer"
                  >
                    {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                  </button>
                </div>

                {mode === "register" && password.length > 0 && (
                  <div className="mt-2 flex items-center gap-1.5">
                    {[1, 2, 3].map((lvl) => (
                      <span
                        key={lvl}
                        className={`h-1 flex-1 rounded-full transition ${
                          passwordStrength >= lvl
                            ? lvl === 1
                              ? "bg-rose-500"
                              : lvl === 2
                                ? "bg-amber-400"
                                : "bg-emerald-400"
                            : "bg-white/10"
                        }`}
                      />
                    ))}
                    <span className="ml-1 text-[10px] text-slate-400">
                      {passwordStrength === 1
                        ? "Min 8 chars"
                        : passwordStrength === 2
                          ? "Good"
                          : "Strong"}
                    </span>
                  </div>
                )}
              </div>

              <button
                type="submit"
                disabled={busy}
                className="flex w-full items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-violet-600 via-purple-600 to-sky-500 py-2.5 text-sm font-semibold text-white shadow-lg shadow-violet-600/30 transition hover:opacity-95 disabled:opacity-50 cursor-pointer"
              >
                <Sparkles className="h-4 w-4" />
                {busy
                  ? "Please wait..."
                  : mode === "login"
                    ? "Sign In to Workspace"
                    : "Create Account & Send Code"}
                <ArrowRight className="h-4 w-4" />
              </button>

              {mode === "login" && (
                <div className="pt-1 text-center text-xs text-slate-400">
                  Have a verification code?{" "}
                  <button
                    type="button"
                    onClick={() => {
                      setMode("verify");
                      setError(null);
                      setNotice(null);
                    }}
                    className="text-sky-400 hover:underline cursor-pointer"
                  >
                    Verify email
                  </button>
                </div>
              )}
            </form>
          )}

          {/* EMAIL VERIFICATION FORM */}
          {mode === "verify" && (
            <form onSubmit={handleVerifySubmit} className="mt-6 space-y-4">
              <div>
                <label className="mb-1.5 block text-xs font-medium text-slate-300">
                  Email Address
                </label>
                <input
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="you@example.com"
                  className="w-full rounded-xl border border-white/10 bg-[#070b14]/90 px-3.5 py-2.5 text-sm text-white placeholder:text-slate-500 focus:border-violet-500 focus:outline-none"
                />
              </div>

              <div>
                <label className="mb-1.5 block text-xs font-medium text-slate-300">
                  6-Digit Verification Code (sent via Brevo)
                </label>
                <input
                  type="text"
                  inputMode="numeric"
                  maxLength={6}
                  required
                  value={code}
                  onChange={(e) => setCode(e.target.value.replace(/\D/g, ""))}
                  placeholder="123456"
                  className="w-full rounded-xl border border-white/10 bg-[#070b14]/90 px-4 py-3 text-center font-mono text-lg sm:text-xl tracking-[0.28em] sm:tracking-[0.45em] text-white placeholder:text-slate-600 focus:border-violet-500 focus:outline-none"
                />
              </div>

              <button
                type="submit"
                disabled={busy}
                className="flex w-full items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-violet-600 to-sky-500 py-2.5 text-sm font-semibold text-white shadow-lg shadow-violet-600/30 transition hover:opacity-95 disabled:opacity-50 cursor-pointer"
              >
                <ShieldCheck className="h-4 w-4" />
                {busy ? "Verifying..." : "Verify Email Address"}
              </button>

              <div className="flex flex-wrap items-center justify-between gap-2 pt-1 text-xs">
                <button
                  type="button"
                  onClick={handleResendVerification}
                  disabled={busy}
                  className="text-violet-400 hover:text-violet-300 hover:underline cursor-pointer"
                >
                  Resend code via Brevo
                </button>
                {hasToken ? (
                  <Link
                    href="/dashboard"
                    className="inline-flex items-center gap-1 font-semibold text-emerald-400 hover:underline"
                  >
                    Continue to Dashboard <ArrowRight className="h-3.5 w-3.5" />
                  </Link>
                ) : (
                  <button
                    type="button"
                    onClick={() => {
                      setMode("login");
                      setError(null);
                    }}
                    className="text-slate-400 hover:text-white cursor-pointer"
                  >
                    Back to Sign In
                  </button>
                )}
              </div>
            </form>
          )}

          {/* FORGOT PASSWORD FORM */}
          {mode === "forgot" && (
            <form onSubmit={handleForgotSubmit} className="mt-6 space-y-4">
              <div>
                <label className="mb-1.5 block text-xs font-medium text-slate-300">
                  Registered Email Address
                </label>
                <div className="relative">
                  <Mail className="pointer-events-none absolute left-3.5 top-3 h-4 w-4 text-slate-500" />
                  <input
                    type="email"
                    required
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="you@example.com"
                    className="w-full rounded-xl border border-white/10 bg-[#070b14]/90 pl-10 pr-3.5 py-2.5 text-sm text-white placeholder:text-slate-500 focus:border-violet-500 focus:outline-none"
                  />
                </div>
              </div>

              <button
                type="submit"
                disabled={busy}
                className="flex w-full items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-violet-600 to-purple-600 py-2.5 text-sm font-semibold text-white shadow-lg shadow-violet-600/30 transition hover:opacity-95 disabled:opacity-50 cursor-pointer"
              >
                <Mail className="h-4 w-4" />
                {busy ? "Sending via Brevo..." : "Send Password Reset Code"}
              </button>

              <div className="flex items-center justify-between pt-1 text-xs">
                <button
                  type="button"
                  onClick={() => {
                    setMode("login");
                    setError(null);
                    setNotice(null);
                  }}
                  className="text-slate-400 hover:text-white cursor-pointer"
                >
                  ← Back to Sign In
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setMode("reset");
                    setError(null);
                  }}
                  className="text-sky-400 hover:underline cursor-pointer"
                >
                  Already have a code?
                </button>
              </div>
            </form>
          )}

          {/* RESET PASSWORD FORM */}
          {mode === "reset" && (
            <form onSubmit={handleResetSubmit} className="mt-6 space-y-4">
              <div>
                <label className="mb-1.5 block text-xs font-medium text-slate-300">
                  Email Address
                </label>
                <input
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="you@example.com"
                  className="w-full rounded-xl border border-white/10 bg-[#070b14]/90 px-3.5 py-2.5 text-sm text-white placeholder:text-slate-500 focus:border-violet-500 focus:outline-none"
                />
              </div>

              <div>
                <label className="mb-1.5 block text-xs font-medium text-slate-300">
                  6-Digit Reset Code
                </label>
                <input
                  type="text"
                  inputMode="numeric"
                  maxLength={6}
                  required
                  value={code}
                  onChange={(e) => setCode(e.target.value.replace(/\D/g, ""))}
                  placeholder="123456"
                  className="w-full rounded-xl border border-white/10 bg-[#070b14]/90 px-4 py-2.5 text-center font-mono text-base sm:text-lg tracking-[0.25em] sm:tracking-[0.4em] text-white placeholder:text-slate-600 focus:border-violet-500 focus:outline-none"
                />
              </div>

              <div>
                <label className="mb-1.5 block text-xs font-medium text-slate-300">
                  New Password
                </label>
                <div className="relative">
                  <KeyRound className="pointer-events-none absolute left-3.5 top-3 h-4 w-4 text-slate-500" />
                  <input
                    type={showPassword ? "text" : "password"}
                    required
                    minLength={8}
                    value={newPassword}
                    onChange={(e) => setNewPassword(e.target.value)}
                    placeholder="At least 8 characters"
                    className="w-full rounded-xl border border-white/10 bg-[#070b14]/90 pl-10 pr-10 py-2.5 text-sm text-white placeholder:text-slate-500 focus:border-violet-500 focus:outline-none"
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword((s) => !s)}
                    className="absolute right-3 top-2.5 text-slate-400 hover:text-slate-200 cursor-pointer"
                  >
                    {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                  </button>
                </div>
              </div>

              <button
                type="submit"
                disabled={busy}
                className="flex w-full items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-violet-600 to-sky-500 py-2.5 text-sm font-semibold text-white shadow-lg shadow-violet-600/30 transition hover:opacity-95 disabled:opacity-50 cursor-pointer"
              >
                {busy ? "Resetting..." : "Set New Password"}
              </button>

              <div className="flex items-center justify-between pt-1 text-xs">
                <button
                  type="button"
                  onClick={() => {
                    setMode("forgot");
                    setError(null);
                  }}
                  className="text-violet-400 hover:underline cursor-pointer"
                >
                  Request new code
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setMode("login");
                    setError(null);
                  }}
                  className="text-slate-400 hover:text-white cursor-pointer"
                >
                  Back to Sign In
                </button>
              </div>
            </form>
          )}
        </div>
      </div>
    </div>
  );
}
