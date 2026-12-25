"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowRight,
  ArrowUpRight,
  Bell,
  Bookmark,
  Bot,
  Briefcase,
  Check,
  Compass,
  Filter,
  Globe,
  Laptop,
  LocateFixed,
  MapPin,
  Play,
  Plus,
  RefreshCw,
  Rocket,
  SlidersHorizontal,
  Sparkles,
  TrendingUp,
  X,
  Zap,
} from "lucide-react";
import {
  AgentStartResult,
  apiFetch,
  JobsSplitResponse,
  JobSummary,
  LocationCatalogCountry,
  NearbyMapPoint,
  PreferencesData,
} from "@/lib/api";
import { Badge, Button, Card, Input } from "@/components/ui";
import { scoreBadgeColor } from "@/lib/utils";

const QUICK_ROLE_SUGGESTIONS = [
  "AI Engineer",
  "Full Stack Developer",
  "Python Developer",
  "Backend Engineer",
  "Software Engineer",
  "Data Analyst",
  "Product Manager",
  "UI/UX Designer",
  "Digital Marketing",
];

const DEFAULT_CATALOG: Record<string, LocationCatalogCountry> = {
  IN: {
    name: "India",
    code: "IN",
    states: {
      Punjab: ["Mohali", "Chandigarh", "Ludhiana", "Jalandhar", "Amritsar", "Patiala", "Zirakpur", "Bathinda"],
      Chandigarh: ["Chandigarh", "Mohali", "Panchkula"],
      Haryana: ["Gurugram", "Faridabad", "Panchkula", "Ambala", "Panipat", "Karnal"],
      Delhi: ["New Delhi", "Delhi NCR"],
      Karnataka: ["Bengaluru", "Mysuru", "Mangaluru", "Hubballi"],
      Maharashtra: ["Mumbai", "Pune", "Navi Mumbai", "Thane", "Nagpur", "Nashik"],
      Telangana: ["Hyderabad", "Warangal"],
      "Tamil Nadu": ["Chennai", "Coimbatore", "Madurai"],
      "Uttar Pradesh": ["Noida", "Greater Noida", "Lucknow", "Ghaziabad", "Kanpur"],
      Gujarat: ["Ahmedabad", "Gandhinagar", "Surat", "Vadodara"],
      Rajasthan: ["Jaipur", "Jodhpur", "Udaipur"],
      Kerala: ["Kochi", "Thiruvananthapuram", "Kozhikode"],
      "West Bengal": ["Kolkata", "Siliguri"],
      "Madhya Pradesh": ["Indore", "Bhopal"],
      "Himachal Pradesh": ["Shimla", "Baddi", "Dharamshala"],
      Uttarakhand: ["Dehradun", "Haridwar"],
      Odisha: ["Bhubaneswar", "Cuttack"],
      Bihar: ["Patna"],
      Jharkhand: ["Ranchi", "Jamshedpur"],
      Assam: ["Guwahati"],
      Goa: ["Panaji", "Margao"],
      "Andhra Pradesh": ["Visakhapatnam", "Vijayawada", "Tirupati"],
      Chhattisgarh: ["Raipur"],
      "Jammu and Kashmir": ["Jammu", "Srinagar"],
    },
  },
  US: {
    name: "United States",
    code: "US",
    states: {
      California: ["San Francisco", "San Jose", "Palo Alto", "Los Angeles", "San Diego"],
      "New York": ["New York City", "Brooklyn"],
      Texas: ["Austin", "Dallas", "Houston"],
      Washington: ["Seattle", "Bellevue", "Redmond"],
      Massachusetts: ["Boston", "Cambridge"],
      Illinois: ["Chicago"],
      Georgia: ["Atlanta"],
      Florida: ["Miami", "Tampa"],
      Colorado: ["Denver", "Boulder"],
    },
  },
  GB: {
    name: "United Kingdom",
    code: "GB",
    states: {
      England: ["London", "Manchester", "Birmingham", "Bristol", "Cambridge"],
      Scotland: ["Edinburgh", "Glasgow"],
    },
  },
  CA: {
    name: "Canada",
    code: "CA",
    states: {
      Ontario: ["Toronto", "Ottawa", "Waterloo"],
      "British Columbia": ["Vancouver"],
      Quebec: ["Montreal"],
    },
  },
  DE: {
    name: "Germany",
    code: "DE",
    states: {
      Berlin: ["Berlin"],
      Bavaria: ["Munich"],
      Hesse: ["Frankfurt"],
    },
  },
  AE: {
    name: "United Arab Emirates",
    code: "AE",
    states: {
      Dubai: ["Dubai"],
      "Abu Dhabi": ["Abu Dhabi"],
    },
  },
  SG: {
    name: "Singapore",
    code: "SG",
    states: {
      Singapore: ["Singapore"],
    },
  },
  AU: {
    name: "Australia",
    code: "AU",
    states: {
      "New South Wales": ["Sydney"],
      Victoria: ["Melbourne"],
    },
  },
};

const RADIUS_OPTIONS = [
  { label: "Within 25 km", value: 25 },
  { label: "Within 50 km", value: 50 },
  { label: "Within 100 km", value: 100 },
  { label: "Within 150 km", value: 150 },
  { label: "Whole State", value: -1 },
  { label: "Whole Country", value: 0 },
];

function formatSalaryBadge(job: JobSummary): string | null {
  if (job.salary_min === null && job.salary_max === null) return null;
  const cur = (job.currency || "USD").toUpperCase();
  const fmtNum = (val: number) => {
    if (cur === "INR") {
      if (val >= 100000) return `${(val / 100000).toFixed(val % 100000 === 0 ? 0 : 1)}`;
      return `${Math.round(val / 1000)}K`;
    }
    if (val >= 1000) return `${Math.round(val / 1000)}K`;
    return String(val);
  };
  const prefix = cur === "INR" ? "₹" : cur === "EUR" ? "€" : cur === "GBP" ? "£" : "$";
  const suffix = cur === "INR" && ((job.salary_max || job.salary_min || 0) >= 100000) ? " LPA" : "";
  if (job.salary_min !== null && job.salary_max !== null && job.salary_min !== job.salary_max) {
    return `${prefix}${fmtNum(job.salary_min)}–${fmtNum(job.salary_max)}${suffix}`;
  }
  const single = job.salary_max ?? job.salary_min ?? 0;
  return `${prefix}${fmtNum(single)}${suffix}`;
}

function getCompanyInitials(company: string): string {
  const parts = company.trim().split(/\s+/).filter(Boolean);
  if (parts.length >= 2) return `${parts[0][0]}${parts[1][0]}`.toUpperCase();
  return company.slice(0, 2).toUpperCase() || "CO";
}

function getAvatarGradient(company: string): string {
  const gradients = [
    "from-sky-500 to-indigo-600",
    "from-violet-500 to-fuchsia-600",
    "from-emerald-500 to-teal-600",
    "from-amber-500 to-orange-600",
    "from-cyan-500 to-blue-600",
  ];
  let hash = 0;
  for (let i = 0; i < company.length; i += 1) {
    hash = (hash * 31 + company.charCodeAt(i)) % gradients.length;
  }
  return gradients[Math.abs(hash) % gradients.length];
}

function NearbyRadarMap({
  cityAnchor,
  radiusKm,
  points,
}: {
  cityAnchor: string;
  radiusKm: number;
  points: NearbyMapPoint[];
}) {
  const shortCity = cityAnchor.split(",")[0]?.trim() || "Your City";
  const scaleKm = Math.max(radiusKm > 0 ? radiusKm : 120, 30);

  const plotted = useMemo(() => {
    return points.slice(0, 7).map((pt, idx) => {
      const kmNorth = pt.delta_lat * 111.0;
      const kmEast = pt.delta_lon * 96.0;
      let nx = 50 + (kmEast / scaleKm) * 36;
      let ny = 52 - (kmNorth / scaleKm) * 34;
      if (Math.abs(nx - 50) < 4 && Math.abs(ny - 52) < 4) {
        const angle = idx * 2.2 + 0.6;
        nx = 50 + Math.cos(angle) * 16;
        ny = 52 + Math.sin(angle) * 13;
      }
      nx = Math.max(10, Math.min(90, nx));
      ny = Math.max(16, Math.min(86, ny));
      return { ...pt, x: nx, y: ny };
    });
  }, [points, scaleKm]);

  const radarLabel =
    radiusKm === -1
      ? "Radar · Whole State"
      : radiusKm === 0
        ? "Radar · Whole Country"
        : `Radar · ${radiusKm} km radius`;

  return (
    <div className="relative h-40 w-full overflow-hidden rounded-xl border border-indigo-500/25 bg-[#080d1c]">
      <svg
        viewBox="0 0 400 160"
        className="h-full w-full opacity-60"
        preserveAspectRatio="none"
        aria-hidden="true"
      >
        <defs>
          <radialGradient id="radarGlow" cx="50%" cy="52%" r="45%">
            <stop offset="0%" stopColor="#38bdf8" stopOpacity="0.24" />
            <stop offset="65%" stopColor="#6366f1" stopOpacity="0.08" />
            <stop offset="100%" stopColor="#080d1c" stopOpacity="0" />
          </radialGradient>
        </defs>
        <rect width="400" height="160" fill="url(#radarGlow)" />
        <path
          d="M0 32 H400 M0 64 H400 M0 96 H400 M0 128 H400 M50 0 V160 M100 0 V160 M150 0 V160 M200 0 V160 M250 0 V160 M300 0 V160 M350 0 V160"
          stroke="#1e293b"
          strokeWidth="0.8"
        />
        <path
          d="M-10 140 L195 75 L410 18 M30 0 L200 84 L385 155 M95 160 L220 20"
          stroke="#334155"
          strokeWidth="1.6"
          fill="none"
        />
        <circle cx="200" cy="83" r="34" stroke="#38bdf8" strokeOpacity="0.35" strokeDasharray="3 3" fill="none" />
        <circle cx="200" cy="83" r="64" stroke="#818cf8" strokeOpacity="0.25" strokeDasharray="4 4" fill="none" />
      </svg>

      <div className="absolute left-3 top-2.5 rounded-full border border-slate-700/80 bg-[#0b1020]/90 px-2.5 py-0.5 text-[10px] font-medium text-slate-300">
        {radarLabel}
      </div>

      {plotted.map((pt) => (
        <a
          key={pt.id}
          href={pt.apply_url}
          target="_blank"
          rel="noreferrer"
          title={`${pt.title} @ ${pt.company} (${pt.label} · ${pt.distance_km} km)`}
          style={{ left: `${pt.x}%`, top: `${pt.y}%` }}
          className="group absolute -translate-x-1/2 -translate-y-1/2 z-10"
        >
          <span className="flex h-5 w-5 items-center justify-center rounded-full border border-violet-300/60 bg-violet-500/90 text-white shadow-[0_0_10px_rgba(139,92,246,0.7)] transition-transform group-hover:scale-125">
            <MapPin className="h-3 w-3" />
          </span>
          <span className="pointer-events-none absolute left-1/2 top-full mt-1 hidden -translate-x-1/2 whitespace-nowrap rounded bg-slate-950/95 px-2 py-0.5 text-[10px] text-slate-100 border border-slate-700 group-hover:block z-20">
            {pt.company} · {pt.distance_km} km
          </span>
        </a>
      ))}

      <div className="absolute left-1/2 top-[52%] -translate-x-1/2 -translate-y-1/2 flex items-center gap-2 z-10">
        <span className="relative flex h-5 w-5 items-center justify-center">
          <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-sky-400 opacity-50" />
          <span className="relative inline-flex h-3.5 w-3.5 rounded-full border-2 border-white bg-sky-400 shadow-[0_0_12px_rgba(56,189,248,0.9)]" />
        </span>
        <div className="rounded-lg border border-sky-400/35 bg-[#0b1329]/95 px-2.5 py-1 text-[11px] leading-tight text-slate-100 shadow-lg backdrop-blur">
          <div className="font-semibold text-sky-300">You are here</div>
          <div className="text-[10px] text-slate-400">({shortCity})</div>
        </div>
      </div>
    </div>
  );
}

function JobSplitCard({
  job,
  variant,
  onSaveToggle,
}: {
  job: JobSummary;
  variant: "remote" | "nearby";
  onSaveToggle: (id: string, saved: boolean) => void;
}) {
  const salaryLabel = formatSalaryBadge(job);
  const wp =
    job.workplace_normalized || job.workplace_type || (variant === "remote" ? "remote" : "onsite");

  return (
    <div className="group rounded-xl border border-slate-800/90 bg-[#0b1122]/90 p-3.5 transition-all hover:border-indigo-500/45 hover:bg-[#0f172e]/95">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex min-w-0 items-start gap-3">
          <div
            className={`flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br ${getAvatarGradient(
              job.company
            )} text-xs font-bold text-white shadow-inner`}
          >
            {getCompanyInitials(job.company)}
          </div>
          <div className="min-w-0 flex-1 space-y-1">
            <div className="flex flex-wrap items-center gap-1.5">
              <Link
                href={`/jobs/${job.id}`}
                className="truncate text-sm font-semibold text-white hover:text-sky-400"
              >
                {job.title}
              </Link>
              {job.match_score !== null && (
                <Badge className={`text-[10px] ${scoreBadgeColor(job.match_score)}`}>
                  {Math.round(job.match_score)}% match
                </Badge>
              )}
            </div>
            <div className="flex flex-wrap items-center gap-x-2 gap-y-0.5 text-xs text-slate-400">
              <span className="font-medium text-slate-300">{job.company}</span>
              <span>·</span>
              {variant === "remote" ? (
                <span className="inline-flex items-center gap-1 text-sky-300">
                  <Globe className="h-3 w-3" />
                  {job.location && !job.location.toLowerCase().includes("remote")
                    ? `Remote (${job.location})`
                    : job.location || "Remote"}
                </span>
              ) : (
                <span className="inline-flex items-center gap-1 text-cyan-300">
                  <MapPin className="h-3 w-3" />
                  {job.location || "Onsite"}
                  {job.distance_km !== null && job.distance_km !== undefined
                    ? ` · ${job.distance_km} km`
                    : ""}
                </span>
              )}
            </div>

            <div className="flex flex-wrap items-center gap-1.5 pt-0.5">
              {salaryLabel && (
                <span className="rounded-md border border-emerald-500/30 bg-emerald-500/15 px-2 py-0.5 text-[11px] font-medium text-emerald-300">
                  {salaryLabel}
                </span>
              )}
              <span className="rounded-md border border-slate-700/80 bg-slate-800/70 px-2 py-0.5 text-[11px] capitalize text-slate-300">
                {job.employment_type || "Full-time"}
              </span>
              {variant === "nearby" && (
                <span className="rounded-md border border-violet-500/30 bg-violet-500/10 px-2 py-0.5 text-[11px] capitalize text-violet-300">
                  {wp}
                </span>
              )}
              <span className="rounded-md border border-slate-800 bg-slate-900 px-2 py-0.5 text-[10px] text-slate-400">
                {job.primary_source}
              </span>
            </div>
          </div>
        </div>

        <div className="flex shrink-0 items-center justify-between gap-2 sm:flex-col sm:items-end">
          <div className="flex items-center gap-1.5">
            <button
              type="button"
              onClick={() => onSaveToggle(job.id, job.is_saved)}
              title={job.is_saved ? "Saved" : "Save job"}
              className={`rounded-lg border p-2 transition ${
                job.is_saved
                  ? "border-sky-500/40 bg-sky-500/15 text-sky-300"
                  : "border-slate-700 bg-[#0d1428] text-slate-400 hover:border-slate-600 hover:text-slate-200"
              }`}
            >
              <Bookmark className="h-3.5 w-3.5" />
            </button>
            <Link
              href={`/agent?tab=url&url=${encodeURIComponent(job.apply_url)}`}
              className="inline-flex items-center gap-1.5 rounded-lg bg-gradient-to-r from-indigo-500 to-violet-600 px-3.5 py-2 text-xs font-semibold text-white shadow-[0_0_16px_rgba(99,102,241,0.35)] hover:from-indigo-400 hover:to-violet-500"
            >
              {job.application_status === "applied" ? "Applied" : "Apply"}
              <Check className="h-3.5 w-3.5" />
            </Link>
          </div>
          {job.auto_apply_eligible ? (
            <span className="inline-flex items-center gap-1 text-[11px] font-medium text-emerald-400">
              <span className="h-1.5 w-1.5 rounded-full bg-emerald-400 shadow-[0_0_6px_#34d399]" />
              Auto-apply ON
            </span>
          ) : (
            <a
              href={job.apply_url}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1 text-[11px] text-slate-400 hover:text-sky-400"
            >
              Direct Link <ArrowUpRight className="h-3 w-3" />
            </a>
          )}
        </div>
      </div>
    </div>
  );
}

export function SmartJobSplit({
  initialPreferences,
}: {
  initialPreferences?: PreferencesData;
}) {
  const qc = useQueryClient();

  const { data: prefs } = useQuery({
    queryKey: ["preferences"],
    queryFn: () => apiFetch<PreferencesData>("/preferences"),
    initialData: initialPreferences,
  });

  const { data: catalogData } = useQuery({
    queryKey: ["locations-catalog"],
    queryFn: () => apiFetch<{ countries: Record<string, LocationCatalogCountry> }>("/preferences/locations-catalog"),
    staleTime: 1000 * 60 * 60,
  });

  const catalog = catalogData?.countries || DEFAULT_CATALOG;

  // Target Role & Keyword Filters
  const [targetRoles, setTargetRoles] = useState<string[]>(
    initialPreferences?.target_roles?.length
      ? initialPreferences.target_roles
      : ["AI Engineer", "Full Stack Developer"]
  );
  const [newRoleInput, setNewRoleInput] = useState("");
  const [excludedRolesText, setExcludedRolesText] = useState("");

  // Detailed Country -> State -> City -> Radius Filters
  const [countryCode, setCountryCode] = useState<string>(
    initialPreferences?.preferred_country || "IN"
  );
  const [stateName, setStateName] = useState<string>(
    initialPreferences?.preferred_state || "Punjab"
  );
  const [cityAnchor, setCityAnchor] = useState<string>(
    initialPreferences?.preferred_locations?.[0] || "Mohali, Punjab"
  );
  const [radiusKm, setRadiusKm] = useState<number>(
    typeof initialPreferences?.max_distance_km === "number"
      ? initialPreferences.max_distance_km
      : 100
  );
  const [remoteScope, setRemoteScope] = useState<"worldwide" | "country">(
    (initialPreferences?.remote_scope as "worldwide" | "country") || "worldwide"
  );
  const [workplaceMode, setWorkplaceMode] = useState<"both" | "remote" | "onsite">("both");

  // Detailed Job Quality & Eligibility Filters
  const [employmentTypes, setEmploymentTypes] = useState<string[]>(
    initialPreferences?.employment_types?.length
      ? initialPreferences.employment_types
      : ["full-time", "internship"]
  );
  const [maxExp, setMaxExp] = useState<string>(
    initialPreferences?.max_experience_years !== null &&
      initialPreferences?.max_experience_years !== undefined
      ? String(initialPreferences.max_experience_years)
      : "2"
  );
  const [minScore, setMinScore] = useState<number>(65);
  const [recentDays, setRecentDays] = useState<string>("");
  const [hasSalaryOnly, setHasSalaryOnly] = useState(false);
  const [minSalary, setMinSalary] = useState<string>(
    initialPreferences?.min_salary ? String(initialPreferences.min_salary) : ""
  );
  const [intelligentOnly, setIntelligentOnly] = useState(true);
  const [strictRoleFilter, setStrictRoleFilter] = useState(false);
  const [autoApplyEnabled, setAutoApplyEnabled] = useState(true);
  const [autoApplyMinScore, setAutoApplyMinScore] = useState(70);

  const [showAdvanced, setShowAdvanced] = useState(true);
  const [mobilePane, setMobilePane] = useState<"remote" | "nearby">("remote");
  const [prefsHydrated, setPrefsHydrated] = useState(false);
  const [statusBanner, setStatusBanner] = useState<string | null>(null);
  const [detectingLoc, setDetectingLoc] = useState(false);

  const availableStates = useMemo(() => {
    const entry = catalog[countryCode];
    return entry ? Object.keys(entry.states) : [];
  }, [catalog, countryCode]);

  const availableCities = useMemo(() => {
    const entry = catalog[countryCode];
    if (!entry) return [];
    if (stateName && entry.states[stateName]) {
      return entry.states[stateName];
    }
    return Object.values(entry.states).flat();
  }, [catalog, countryCode, stateName]);

  useEffect(() => {
    if (prefs && !prefsHydrated) {
      if (prefs.target_roles?.length) setTargetRoles(prefs.target_roles);
      setExcludedRolesText((prefs.excluded_roles || []).join(", "));
      if (prefs.preferred_country) setCountryCode(prefs.preferred_country);
      if (prefs.preferred_state) setStateName(prefs.preferred_state);
      if (prefs.preferred_locations?.[0]) setCityAnchor(prefs.preferred_locations[0]);
      if (typeof prefs.max_distance_km === "number") {
        setRadiusKm(prefs.max_distance_km);
      }
      if (prefs.remote_scope === "country" || prefs.remote_scope === "worldwide") {
        setRemoteScope(prefs.remote_scope);
      }
      if (prefs.employment_types?.length) setEmploymentTypes(prefs.employment_types);
      if (prefs.max_experience_years !== null && prefs.max_experience_years !== undefined) {
        setMaxExp(String(prefs.max_experience_years));
      }
      if (prefs.min_salary) setMinSalary(String(prefs.min_salary));
      setHasSalaryOnly(Boolean(prefs.has_salary_only));
      if (prefs.recent_days) setRecentDays(String(prefs.recent_days));
      setAutoApplyEnabled(prefs.auto_apply_enabled ?? true);
      setAutoApplyMinScore(prefs.auto_apply_min_score ?? 70);

      const wps = new Set((prefs.workplace_types || []).map((w) => w.toLowerCase()));
      const hasR = wps.has("remote");
      const hasO = wps.has("onsite") || wps.has("hybrid");
      setWorkplaceMode(hasR && hasO ? "both" : hasR ? "remote" : hasO ? "onsite" : "both");
      setPrefsHydrated(true);
    }
  }, [prefs, prefsHydrated]);

  const handleCountryChange = (newCc: string) => {
    setCountryCode(newCc);
    const statesObj = catalog[newCc]?.states || {};
    const firstState = Object.keys(statesObj)[0] || "";
    setStateName(firstState);
    const firstCity = firstState ? statesObj[firstState]?.[0] || "" : "";
    if (firstCity) {
      setCityAnchor(`${firstCity}${firstState ? `, ${firstState}` : ""}`);
    } else {
      setCityAnchor(catalog[newCc]?.name || newCc);
    }
  };

  const handleStateChange = (newState: string) => {
    setStateName(newState);
    if (!newState) {
      setCityAnchor(catalog[countryCode]?.name || countryCode);
      return;
    }
    const cities = catalog[countryCode]?.states?.[newState] || [];
    if (cities.length > 0) {
      setCityAnchor(`${cities[0]}, ${newState}`);
    } else {
      setCityAnchor(newState);
    }
  };

  const handleCitySelect = (cityName: string) => {
    if (!cityName) {
      setCityAnchor(stateName || catalog[countryCode]?.name || "");
      return;
    }
    setCityAnchor(stateName ? `${cityName}, ${stateName}` : cityName);
  };

  const splitQueryParams = useMemo(() => {
    const params = new URLSearchParams();
    params.set("country", countryCode);
    if (stateName) params.set("state", stateName);
    if (cityAnchor.trim()) params.set("location", cityAnchor.trim());
    params.set("radius_km", String(radiusKm));
    params.set("remote_scope", remoteScope);
    params.set("workplace_mode", workplaceMode);
    params.set("intelligent_only", intelligentOnly ? "true" : "false");
    params.set("min_score", String(minScore));
    if (targetRoles.length > 0) {
      params.set("role", targetRoles.join(","));
      if (strictRoleFilter) params.set("strict_roles", "true");
    }
    if (employmentTypes.length > 0) {
      params.set("employment_type", employmentTypes.join(","));
    }
    if (maxExp !== "") {
      params.set("max_experience_years", maxExp);
    }
    if (hasSalaryOnly) {
      params.set("has_salary_only", "true");
    }
    if (recentDays) {
      params.set("recent_days", recentDays);
    }
    params.set("limit", "18");
    return params.toString();
  }, [
    countryCode,
    stateName,
    cityAnchor,
    radiusKm,
    remoteScope,
    workplaceMode,
    intelligentOnly,
    strictRoleFilter,
    targetRoles,
    employmentTypes,
    maxExp,
    minScore,
    hasSalaryOnly,
    recentDays,
  ]);

  const {
    data: splitData,
    isLoading: splitLoading,
  } = useQuery({
    queryKey: ["jobs-split", splitQueryParams],
    queryFn: () => apiFetch<JobsSplitResponse>(`/jobs/split?${splitQueryParams}`),
  });

  const savePrefsMutation = useMutation({
    mutationFn: async (runDiscovery: boolean) => {
      const workplaceList =
        workplaceMode === "remote"
          ? ["remote"]
          : workplaceMode === "onsite"
            ? ["onsite", "hybrid"]
            : ["remote", "hybrid", "onsite"];

      const saved = await apiFetch<PreferencesData>("/preferences", {
        method: "PUT",
        body: JSON.stringify({
          target_roles: targetRoles,
          excluded_roles: excludedRolesText
            .split(",")
            .map((s) => s.trim())
            .filter(Boolean),
          preferred_locations: cityAnchor.trim() ? [cityAnchor.trim()] : [],
          preferred_country: countryCode,
          preferred_state: stateName || null,
          remote_scope: remoteScope,
          workplace_types: workplaceList,
          employment_types: employmentTypes,
          min_salary: minSalary ? Number(minSalary) : null,
          max_experience_years: maxExp ? Number(maxExp) : null,
          max_distance_km: radiusKm,
          auto_apply_min_score: autoApplyMinScore,
          auto_apply_enabled: autoApplyEnabled,
          has_salary_only: hasSalaryOnly,
          recent_days: recentDays ? Number(recentDays) : null,
        }),
      });

      let discoverySummary: string | null = null;
      if (runDiscovery) {
        const startRes = await apiFetch<AgentStartResult>("/agent/start", {
          method: "POST",
          body: JSON.stringify({
            keywords: targetRoles.length ? targetRoles : ["AI Engineer", "Full Stack Developer"],
            location: cityAnchor.trim() || stateName || catalog[countryCode]?.name || "Mohali, Punjab",
            workplace_mode: workplaceMode,
            country: countryCode,
            state: stateName || null,
            radius_km: radiusKm,
            auto_apply: autoApplyEnabled,
          }),
        });
        discoverySummary = startRes.summary;
      }
      await apiFetch("/matches/recompute", { method: "POST" });
      return { saved, discoverySummary };
    },
    onSuccess: ({ discoverySummary }) => {
      qc.invalidateQueries({ queryKey: ["preferences"] });
      qc.invalidateQueries({ queryKey: ["jobs-split"] });
      qc.invalidateQueries({ queryKey: ["jobs"] });
      qc.invalidateQueries({ queryKey: ["dashboard"] });
      setStatusBanner(
        discoverySummary
          ? `Filters saved & live search finished: ${discoverySummary}`
          : "Detailed filters saved & match scores updated!"
      );
    },
    onError: (err) => {
      setStatusBanner(
        `Could not complete search: ${err instanceof Error ? err.message : "Request failed"}`
      );
    },
  });

  const saveJobMutation = useMutation({
    mutationFn: ({ id, saved }: { id: string; saved: boolean }) =>
      apiFetch(`/jobs/${id}/save`, { method: saved ? "DELETE" : "POST" }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["jobs-split"] });
      qc.invalidateQueries({ queryKey: ["jobs"] });
      qc.invalidateQueries({ queryKey: ["dashboard"] });
    },
  });

  const handleToggleRole = (role: string) => {
    setTargetRoles((prev) =>
      prev.includes(role) ? prev.filter((r) => r !== role) : [...prev, role]
    );
  };

  const handleAddRole = () => {
    const cleaned = newRoleInput.trim();
    if (!cleaned) return;
    if (!targetRoles.some((r) => r.toLowerCase() === cleaned.toLowerCase())) {
      setTargetRoles((prev) => [...prev, cleaned]);
    }
    setNewRoleInput("");
  };

  const handleToggleEmpType = (emp: string) => {
    setEmploymentTypes((prev) =>
      prev.includes(emp) ? prev.filter((e) => e !== emp) : [...prev, emp]
    );
  };

  const handleDetectLocation = () => {
    if (typeof window === "undefined" || !("geolocation" in navigator)) {
      setStatusBanner("Browser geolocation is unavailable — choose your Country, State & City manually.");
      return;
    }
    setDetectingLoc(true);
    navigator.geolocation.getCurrentPosition(
      async (pos) => {
        try {
          const res = await apiFetch<{
            location: string;
            country?: string;
            state?: string;
          }>("/preferences/detect-location", {
            method: "POST",
            body: JSON.stringify({
              lat: pos.coords.latitude,
              lon: pos.coords.longitude,
            }),
          });
          if (res.country) setCountryCode(res.country);
          if (res.state) setStateName(res.state);
          setCityAnchor(res.location);
          setStatusBanner(`GPS detected: ${res.location} (${radiusKm > 0 ? `${radiusKm} km radius` : "State/Country scope"})`);
        } catch {
          setStatusBanner("Could not resolve GPS coordinates — select your Country & State below.");
        } finally {
          setDetectingLoc(false);
        }
      },
      () => {
        setDetectingLoc(false);
        setStatusBanner("Location permission denied — pick Country, State & City below.");
      },
      { timeout: 7000 }
    );
  };

  const remoteJobs = splitData?.remote_jobs || [];
  const nearbyJobs = splitData?.nearby_jobs || [];
  const selectedCountryName = catalog[countryCode]?.name || countryCode;

  return (
    <section className="space-y-4">
      {/* Detailed Smart Agent Filter & Targeting Command Bar */}
      <Card className="space-y-4 border-indigo-500/30 bg-gradient-to-br from-[#0d1326] via-[#0b1020] to-[#110e24] p-4 sm:p-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-sky-500/20 to-violet-500/20 border border-sky-400/30 text-sky-300">
              <SlidersHorizontal className="h-4 w-4" />
            </div>
            <div>
              <h2 className="text-sm sm:text-base font-semibold text-white">
                Detailed Job Agent Filters &amp; Location Controls
              </h2>
              <p className="text-xs text-slate-400">
                Choose your exact roles, country, state, city, radius &amp; minimum match quality — only matching roles appear.
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={() => setAutoApplyEnabled((v) => !v)}
              className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-medium transition ${
                autoApplyEnabled
                  ? "border-emerald-500/40 bg-emerald-500/15 text-emerald-300"
                  : "border-slate-700 bg-slate-900 text-slate-400"
              }`}
            >
              <Zap className="h-3.5 w-3.5" />
              Auto-Apply ≥ {autoApplyMinScore}% {autoApplyEnabled ? "ON" : "OFF"}
            </button>
            <Button
              variant="secondary"
              onClick={() => savePrefsMutation.mutate(false)}
              disabled={savePrefsMutation.isPending}
              className="text-xs"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${savePrefsMutation.isPending ? "animate-spin" : ""}`} />
              Save Filters
            </Button>
            <Button
              onClick={() => savePrefsMutation.mutate(true)}
              disabled={savePrefsMutation.isPending}
              className="bg-gradient-to-r from-sky-500 to-indigo-600 text-xs font-semibold text-white hover:from-sky-400 hover:to-indigo-500"
            >
              <Play className="h-3.5 w-3.5" />
              {savePrefsMutation.isPending ? "Finding Live Jobs..." : "Save & Find Live Jobs"}
            </Button>
          </div>
        </div>

        {/* 1. Target Roles (100% User Driven) */}
        <div className="space-y-2 rounded-xl border border-slate-800/80 bg-[#080c18]/80 p-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-slate-200">
              <Briefcase className="h-3.5 w-3.5 text-sky-400" />
              Roles You Want (Type Any Role)
              {splitData?.filtered_irrelevant_count ? (
                <span className="rounded-full border border-emerald-500/30 bg-emerald-500/10 px-2 py-0.5 text-[10px] font-medium text-emerald-300">
                  Blocked {splitData.filtered_irrelevant_count} off-track / foreign / low-score roles
                </span>
              ) : null}
            </span>
            <div className="flex flex-wrap items-center gap-3">
              <label className="inline-flex cursor-pointer items-center gap-1.5 text-[11px] text-sky-300">
                <input
                  type="checkbox"
                  checked={intelligentOnly}
                  onChange={(e) => setIntelligentOnly(e.target.checked)}
                  className="rounded border-slate-700 bg-slate-900 text-sky-500"
                />
                Strict Role Alignment ON
              </label>
              <label className="inline-flex cursor-pointer items-center gap-1.5 text-[11px] text-slate-400">
                <input
                  type="checkbox"
                  checked={strictRoleFilter}
                  onChange={(e) => setStrictRoleFilter(e.target.checked)}
                  className="rounded border-slate-700 bg-slate-900 text-sky-500"
                />
                Exact title text only
              </label>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-1.5">
            {Array.from(new Set([...targetRoles, ...QUICK_ROLE_SUGGESTIONS])).map((role) => {
              const active = targetRoles.includes(role);
              return (
                <button
                  key={role}
                  type="button"
                  onClick={() => handleToggleRole(role)}
                  className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-1 text-xs transition ${
                    active
                      ? "border-sky-400/50 bg-sky-500/20 text-sky-200 shadow-[0_0_10px_rgba(56,189,248,0.18)]"
                      : "border-slate-800 bg-[#0d1324] text-slate-400 hover:border-slate-700 hover:text-slate-200"
                  }`}
                >
                  {active ? <Check className="h-3 w-3 text-sky-300" /> : <Plus className="h-3 w-3" />}
                  {role}
                </button>
              );
            })}
            <div className="flex items-center gap-1">
              <input
                type="text"
                value={newRoleInput}
                onChange={(e) => setNewRoleInput(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter") {
                    e.preventDefault();
                    handleAddRole();
                  }
                }}
                placeholder="+ Type any role (e.g. DevOps, Sales)..."
                className="w-56 rounded-full border border-slate-700 bg-[#0b0f17] px-3 py-1 text-xs text-slate-200 placeholder:text-slate-500 focus:border-sky-500 focus:outline-none"
              />
              {newRoleInput.trim() && (
                <button
                  type="button"
                  onClick={handleAddRole}
                  className="rounded-full bg-sky-500 px-2.5 py-1 text-[11px] font-semibold text-slate-950"
                >
                  Add
                </button>
              )}
            </div>
          </div>
        </div>

        {/* 2. Country -> State -> City -> Radius Cascading Location Filter */}
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-12">
          <div className="lg:col-span-2 space-y-1">
            <label className="text-[11px] font-medium text-slate-400">Country (Onsite Scope)</label>
            <select
              value={countryCode}
              onChange={(e) => handleCountryChange(e.target.value)}
              className="w-full rounded-lg border border-slate-700 bg-[#0b0f17] px-2.5 py-2 text-xs text-slate-100 focus:border-cyan-400 focus:outline-none"
            >
              {Object.values(catalog).map((c) => (
                <option key={c.code} value={c.code}>
                  {c.name}
                </option>
              ))}
            </select>
          </div>

          <div className="lg:col-span-3 space-y-1">
            <label className="text-[11px] font-medium text-slate-400">State / Province / UT</label>
            <select
              value={stateName}
              onChange={(e) => handleStateChange(e.target.value)}
              className="w-full rounded-lg border border-slate-700 bg-[#0b0f17] px-2.5 py-2 text-xs text-slate-100 focus:border-cyan-400 focus:outline-none"
            >
              <option value="">All States in {selectedCountryName}</option>
              {availableStates.map((st) => (
                <option key={st} value={st}>
                  {st}
                </option>
              ))}
            </select>
          </div>

          <div className="lg:col-span-4 space-y-1">
            <label className="text-[11px] font-medium text-slate-400">City / Area (or Type Custom City)</label>
            <div className="flex gap-1.5">
              <select
                value={
                  availableCities.find((c) =>
                    cityAnchor.toLowerCase().startsWith(c.toLowerCase())
                  ) || "__custom"
                }
                onChange={(e) => {
                  if (e.target.value !== "__custom") handleCitySelect(e.target.value);
                }}
                className="w-36 shrink-0 rounded-lg border border-slate-700 bg-[#0b0f17] px-2 py-2 text-xs text-slate-100 focus:border-cyan-400 focus:outline-none"
              >
                <option value="">All Cities</option>
                {availableCities.map((ct) => (
                  <option key={ct} value={ct}>
                    {ct}
                  </option>
                ))}
                <option value="__custom">Custom...</option>
              </select>
              <input
                value={cityAnchor}
                onChange={(e) => setCityAnchor(e.target.value)}
                placeholder="City, State"
                className="min-w-0 flex-1 rounded-lg border border-slate-700 bg-[#0b0f17] px-2.5 py-2 text-xs text-slate-100 focus:border-cyan-400 focus:outline-none"
              />
              <button
                type="button"
                onClick={handleDetectLocation}
                disabled={detectingLoc}
                title="Detect my current city via GPS"
                className="inline-flex shrink-0 items-center gap-1 rounded-lg border border-cyan-500/35 bg-cyan-500/10 px-2.5 py-2 text-xs font-medium text-cyan-300 hover:bg-cyan-500/20 disabled:opacity-50"
              >
                <LocateFixed className="h-3.5 w-3.5" />
              </button>
            </div>
          </div>

          <div className="lg:col-span-3 space-y-1">
            <label className="text-[11px] font-medium text-slate-400">
              Onsite Distance Radius
            </label>
            <select
              value={radiusKm}
              onChange={(e) => setRadiusKm(Number(e.target.value))}
              className="w-full rounded-lg border border-slate-700 bg-[#0b0f17] px-3 py-2 text-xs text-slate-100 focus:border-cyan-400 focus:outline-none"
            >
              {RADIUS_OPTIONS.map((opt) => (
                <option key={opt.value} value={opt.value}>
                  {opt.label}
                </option>
              ))}
            </select>
          </div>
        </div>

        {/* 3. Workplace Mode + Remote Scope + Min Quality + Experience */}
        <div className="grid gap-3 md:grid-cols-12 items-end">
          <div className="md:col-span-4 space-y-1">
            <label className="text-[11px] font-medium text-slate-400">Workplace Mode</label>
            <div className="grid grid-cols-3 rounded-lg border border-slate-700 bg-[#0b0f17] p-0.5 text-xs">
              {(
                [
                  { id: "both", label: "Split Both" },
                  { id: "remote", label: "Remote Only" },
                  { id: "onsite", label: "Onsite/Hybrid" },
                ] as const
              ).map((m) => (
                <button
                  key={m.id}
                  type="button"
                  onClick={() => setWorkplaceMode(m.id)}
                  className={`rounded-md px-2 py-1.5 font-medium transition ${
                    workplaceMode === m.id
                      ? "bg-indigo-600 text-white"
                      : "text-slate-400 hover:text-slate-200"
                  }`}
                >
                  {m.label}
                </button>
              ))}
            </div>
          </div>

          <div className="md:col-span-3 space-y-1">
            <label className="text-[11px] font-medium text-slate-400">Remote Region Scope</label>
            <select
              value={remoteScope}
              onChange={(e) => setRemoteScope(e.target.value as "worldwide" | "country")}
              className="w-full rounded-lg border border-slate-700 bg-[#0b0f17] px-2.5 py-2 text-xs text-slate-100"
            >
              <option value="worldwide">Worldwide Remote</option>
              <option value="country">Remote in {selectedCountryName} Only</option>
            </select>
          </div>

          <div className="md:col-span-3 space-y-1">
            <label className="text-[11px] font-medium text-slate-400">Min Match Quality</label>
            <select
              value={minScore}
              onChange={(e) => setMinScore(Number(e.target.value))}
              className="w-full rounded-lg border border-slate-700 bg-[#0b0f17] px-2.5 py-2 text-xs text-slate-100"
            >
              <option value={65}>65%+ Quality Match (Clean)</option>
              <option value={70}>70%+ Strong / Auto-Apply</option>
              <option value={80}>80%+ Top Picks Only</option>
              <option value={55}>55%+ Broader</option>
              <option value={0}>Show All (Not Recommended)</option>
            </select>
          </div>

          <div className="md:col-span-2 space-y-1">
            <label className="text-[11px] font-medium text-slate-400">Max Experience</label>
            <select
              value={maxExp}
              onChange={(e) => setMaxExp(e.target.value)}
              className="w-full rounded-lg border border-slate-700 bg-[#0b0f17] px-2.5 py-2 text-xs text-slate-100"
            >
              <option value="">Any Exp</option>
              <option value="1">0–1 yr (Fresher)</option>
              <option value="2">0–2 yrs</option>
              <option value="3">0–3 yrs</option>
              <option value="5">0–5 yrs</option>
              <option value="10">5–10 yrs</option>
            </select>
          </div>
        </div>

        {/* 4. Employment Type + Toggleable Detailed PM Filters */}
        <div className="flex flex-wrap items-center justify-between gap-2 border-t border-slate-800/80 pt-2.5">
          <div className="flex flex-wrap items-center gap-1.5">
            {["full-time", "internship", "contract", "part-time"].map((emp) => {
              const active = employmentTypes.includes(emp);
              return (
                <button
                  key={emp}
                  type="button"
                  onClick={() => handleToggleEmpType(emp)}
                  className={`rounded-md border px-2.5 py-1 text-[11px] capitalize transition ${
                    active
                      ? "border-violet-400/50 bg-violet-500/20 text-violet-200"
                      : "border-slate-800 bg-[#0b0f17] text-slate-400"
                  }`}
                >
                  {emp}
                </button>
              );
            })}
          </div>

          <button
            type="button"
            onClick={() => setShowAdvanced((v) => !v)}
            className="inline-flex items-center gap-1 text-xs text-sky-400 hover:text-sky-300"
          >
            <Filter className="h-3.5 w-3.5" />
            {showAdvanced ? "Hide Extra Filters" : "More Filters (Salary, Exclusions, Freshness)"}
          </button>
        </div>

        {showAdvanced && (
          <div className="grid gap-3 rounded-xl border border-slate-800 bg-[#070b16] p-3 sm:grid-cols-4">
            <div className="sm:col-span-2">
              <label className="mb-1 block text-[11px] text-slate-400">
                Excluded Roles / Keywords (comma-separated)
              </label>
              <Input
                value={excludedRolesText}
                onChange={(e) => setExcludedRolesText(e.target.value)}
                placeholder="e.g. PHP, WordPress, Kernel, Support, BPO"
                className="text-xs"
              />
            </div>
            <div>
              <label className="mb-1 block text-[11px] text-slate-400">Posted Freshness</label>
              <select
                value={recentDays}
                onChange={(e) => setRecentDays(e.target.value)}
                className="w-full rounded-lg border border-slate-700 bg-[#0b0f17] px-2.5 py-2 text-xs text-slate-200"
              >
                <option value="">Anytime</option>
                <option value="1">Last 24 hours</option>
                <option value="7">Last 7 days</option>
                <option value="14">Last 14 days</option>
                <option value="30">Last 30 days</option>
              </select>
            </div>
            <div className="flex flex-col justify-between gap-2">
              <div className="grid grid-cols-2 gap-1.5">
                <div>
                  <label className="mb-1 block text-[10px] text-slate-400">Min Salary</label>
                  <Input
                    type="number"
                    placeholder="e.g. 600000"
                    value={minSalary}
                    onChange={(e) => setMinSalary(e.target.value)}
                    className="text-xs"
                  />
                </div>
                <div>
                  <label className="mb-1 block text-[10px] text-slate-400">Auto-Apply %</label>
                  <Input
                    type="number"
                    min={50}
                    max={95}
                    value={autoApplyMinScore}
                    onChange={(e) => setAutoApplyMinScore(Number(e.target.value) || 70)}
                    className="text-xs"
                  />
                </div>
              </div>
              <label className="inline-flex cursor-pointer items-center gap-2 text-xs text-slate-300">
                <input
                  type="checkbox"
                  checked={hasSalaryOnly}
                  onChange={(e) => setHasSalaryOnly(e.target.checked)}
                />
                Salary Disclosed Only
              </label>
            </div>
          </div>
        )}

        {statusBanner && (
          <div className="flex items-center justify-between rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-3 py-2 text-xs text-emerald-200">
            <span>{statusBanner}</span>
            <button type="button" onClick={() => setStatusBanner(null)}>
              <X className="h-3.5 w-3.5 text-emerald-300" />
            </button>
          </div>
        )}
      </Card>

      {/* Mobile Tab Switcher */}
      {workplaceMode === "both" && (
        <div className="grid grid-cols-2 gap-2 xl:hidden">
          <button
            type="button"
            onClick={() => setMobilePane("remote")}
            className={`flex items-center justify-center gap-2 rounded-xl border px-3 py-2.5 text-xs font-semibold transition ${
              mobilePane === "remote"
                ? "border-sky-500/50 bg-sky-500/15 text-sky-200"
                : "border-slate-800 bg-[#0d1324] text-slate-400"
            }`}
          >
            <Laptop className="h-4 w-4" />
            Remote Jobs ({splitData?.remote_total ?? 0})
          </button>
          <button
            type="button"
            onClick={() => setMobilePane("nearby")}
            className={`flex items-center justify-center gap-2 rounded-xl border px-3 py-2.5 text-xs font-semibold transition ${
              mobilePane === "nearby"
                ? "border-cyan-500/50 bg-cyan-500/15 text-cyan-200"
                : "border-slate-800 bg-[#0d1324] text-slate-400"
            }`}
          >
            <MapPin className="h-4 w-4" />
            Onsite in {selectedCountryName} ({splitData?.nearby_total ?? 0})
          </button>
        </div>
      )}

      {/* Dual-Pane Workspace */}
      <div
        className={`grid gap-5 ${
          workplaceMode === "both" ? "xl:grid-cols-2" : "grid-cols-1"
        }`}
      >
        {/* LEFT PANE: Remote Jobs */}
        {workplaceMode !== "onsite" && (
          <Card
            className={`${
              workplaceMode === "both" && mobilePane !== "remote" ? "hidden xl:flex" : "flex"
            } flex-col justify-between space-y-4 border-sky-500/35 bg-gradient-to-b from-[#0d1428] to-[#090e1c] p-4 sm:p-5`}
          >
            <div className="space-y-4">
              <div className="flex items-start justify-between gap-3">
                <div className="flex items-center gap-3">
                  <div className="flex h-11 w-11 items-center justify-center rounded-xl border border-sky-400/35 bg-sky-500/15 text-sky-300 shadow-[0_0_20px_rgba(56,189,248,0.2)]">
                    <Laptop className="h-5 w-5" />
                  </div>
                  <div>
                    <div className="flex items-center gap-2">
                      <h3 className="text-lg font-bold text-white">Remote Jobs</h3>
                      <Badge className="border-sky-500/40 bg-sky-500/15 text-sky-300">
                        {splitData?.remote_total ?? 0}
                      </Badge>
                    </div>
                    <p className="text-xs text-slate-400">
                      {remoteScope === "country"
                        ? `Remote roles in ${selectedCountryName} · ≥ ${minScore}% match`
                        : `Work from anywhere 🌐 · ≥ ${minScore}% match`}
                    </p>
                  </div>
                </div>
                <Link
                  href="/jobs?workplace=remote"
                  className="inline-flex items-center gap-1 rounded-lg border border-indigo-400/35 bg-indigo-500/15 px-3 py-1.5 text-xs font-semibold text-indigo-200 hover:bg-indigo-500/25"
                >
                  View All <ArrowRight className="h-3.5 w-3.5" />
                </Link>
              </div>

              {splitLoading ? (
                <div className="py-10 text-center text-xs text-slate-400">
                  Finding quality remote matches...
                </div>
              ) : remoteJobs.length === 0 ? (
                <div className="rounded-xl border border-slate-800 bg-[#080c18] p-6 text-center space-y-2.5">
                  <p className="text-xs text-slate-300">
                    No remote jobs matched your selected roles above {minScore}% right now.
                  </p>
                  <div className="flex flex-wrap justify-center gap-2">
                    <Button onClick={() => savePrefsMutation.mutate(true)} className="text-xs">
                      <Bot className="h-3.5 w-3.5" />
                      Find Live Remote Jobs
                    </Button>
                  </div>
                </div>
              ) : (
                <div className="space-y-2.5 max-h-[540px] overflow-y-auto pr-1">
                  {remoteJobs.slice(0, 8).map((job) => (
                    <JobSplitCard
                      key={job.id}
                      job={job}
                      variant="remote"
                      onSaveToggle={(id, saved) => saveJobMutation.mutate({ id, saved })}
                    />
                  ))}
                </div>
              )}
            </div>

            <div className="flex items-center gap-3 rounded-xl border border-indigo-500/30 bg-indigo-950/30 px-4 py-3 text-xs">
              <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-indigo-500/20 text-indigo-300">
                <Rocket className="h-4 w-4" />
              </div>
              <div>
                <div className="font-semibold text-white">Filtered strictly to your choices</div>
                <div className="text-[11px] text-slate-400">
                  Roles:{" "}
                  <span className="text-sky-300">
                    {targetRoles.slice(0, 3).join(", ") || "Resume Roles"}
                  </span>{" "}
                  · Quality floor ≥ {minScore}%
                </div>
              </div>
            </div>
          </Card>
        )}

        {/* RIGHT PANE: Country-Isolated Nearby Onsite & Hybrid Jobs */}
        {workplaceMode !== "remote" && (
          <Card
            className={`${
              workplaceMode === "both" && mobilePane !== "nearby" ? "hidden xl:flex" : "flex"
            } flex-col justify-between space-y-4 border-violet-500/35 bg-gradient-to-b from-[#0e1329] to-[#090d1b] p-4 sm:p-5`}
          >
            <div className="space-y-3.5">
              <div className="flex items-start justify-between gap-3">
                <div className="flex items-center gap-3">
                  <div className="flex h-11 w-11 items-center justify-center rounded-xl border border-cyan-400/35 bg-cyan-500/15 text-cyan-300 shadow-[0_0_20px_rgba(34,211,238,0.2)]">
                    <MapPin className="h-5 w-5" />
                  </div>
                  <div>
                    <div className="flex items-center gap-2">
                      <h3 className="text-lg font-bold text-white">Nearby Onsite Jobs</h3>
                      <Badge className="border-cyan-500/40 bg-cyan-500/15 text-cyan-300">
                        {splitData?.nearby_total ?? 0}
                      </Badge>
                    </div>
                    <p className="text-xs text-slate-400">
                      {selectedCountryName} only · Onsite &amp; Hybrid within{" "}
                      {radiusKm === -1
                        ? stateName || "State"
                        : radiusKm === 0
                          ? selectedCountryName
                          : `${radiusKm} km`}
                    </p>
                  </div>
                </div>
                <Link
                  href={`/jobs?workplace=onsite_hybrid&country=${encodeURIComponent(countryCode)}&state=${encodeURIComponent(stateName)}&location=${encodeURIComponent(cityAnchor)}&radius_km=${radiusKm}`}
                  className="inline-flex items-center gap-1 rounded-lg border border-indigo-400/35 bg-indigo-500/15 px-3 py-1.5 text-xs font-semibold text-indigo-200 hover:bg-indigo-500/25"
                >
                  View All <ArrowRight className="h-3.5 w-3.5" />
                </Link>
              </div>

              <NearbyRadarMap
                cityAnchor={splitData?.city_anchor || cityAnchor}
                radiusKm={radiusKm}
                points={splitData?.map_points || []}
              />

              {splitLoading ? (
                <div className="py-8 text-center text-xs text-slate-400">
                  Scanning {selectedCountryName} onsite &amp; hybrid roles...
                </div>
              ) : nearbyJobs.length === 0 ? (
                <div className="rounded-xl border border-slate-800 bg-[#080c18] p-5 text-center space-y-2.5">
                  <div className="text-xs font-medium text-slate-200">
                    No {selectedCountryName} onsite/hybrid jobs matched your roles (≥ {minScore}%) near{" "}
                    {cityAnchor || stateName || selectedCountryName} yet.
                  </div>
                  <p className="text-[11px] text-slate-400">
                    International jobs outside {selectedCountryName} are strictly hidden. Click below
                    to search live {selectedCountryName} local listings for{" "}
                    {cityAnchor.split(",")[0] || stateName}!
                  </p>
                  <div className="flex flex-wrap justify-center gap-2">
                    {radiusKm > 0 && radiusKm < 150 && (
                      <Button
                        variant="secondary"
                        onClick={() => setRadiusKm(150)}
                        className="text-xs"
                      >
                        <Compass className="h-3.5 w-3.5" />
                        Expand to 150 km
                      </Button>
                    )}
                    <Button
                      variant="secondary"
                      onClick={() => setRadiusKm(-1)}
                      className="text-xs"
                    >
                      Whole {stateName || "State"}
                    </Button>
                    <Button
                      onClick={() => savePrefsMutation.mutate(true)}
                      disabled={savePrefsMutation.isPending}
                      className="text-xs"
                    >
                      <Bot className="h-3.5 w-3.5" />
                      {savePrefsMutation.isPending
                        ? "Searching..."
                        : `Search Live ${cityAnchor.split(",")[0] || selectedCountryName} Jobs`}
                    </Button>
                  </div>
                </div>
              ) : (
                <div className="space-y-2.5 max-h-[360px] overflow-y-auto pr-1">
                  {nearbyJobs.slice(0, 8).map((job) => (
                    <JobSplitCard
                      key={job.id}
                      job={job}
                      variant="nearby"
                      onSaveToggle={(id, saved) => saveJobMutation.mutate({ id, saved })}
                    />
                  ))}
                </div>
              )}
            </div>
          </Card>
        )}
      </div>

      {/* Bottom Automation Strip */}
      <Card className="flex flex-col gap-3 border-indigo-500/30 bg-gradient-to-r from-[#0e152b] via-[#10132d] to-[#171235] p-4 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full border border-cyan-400/35 bg-cyan-500/10 text-cyan-300">
            <Sparkles className="h-5 w-5" />
          </div>
          <div>
            <div className="text-sm font-semibold text-white">Your Job Hunt, Fully Automated</div>
            <div className="text-xs text-slate-400">
              Country-isolated onsite search, tailored resumes &amp; instant inbox receipts.
            </div>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Link
            href="/agent"
            className="inline-flex items-center gap-1.5 rounded-lg border border-amber-400/30 bg-amber-500/10 px-3 py-1.5 text-xs font-medium text-amber-200 hover:bg-amber-500/20"
          >
            <Zap className="h-3.5 w-3.5 text-amber-400" />
            Auto Apply ({splitData?.auto_apply_ready_count ?? 0} ready)
          </Link>
          <Link
            href="/settings"
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-[#0b1020] px-3 py-1.5 text-xs font-medium text-slate-200 hover:border-sky-500"
          >
            <Bell className="h-3.5 w-3.5 text-amber-300" />
            Alerts &amp; Keys
          </Link>
          <Link
            href="/applications"
            className="inline-flex items-center gap-1.5 rounded-lg bg-gradient-to-r from-indigo-500 to-violet-600 px-4 py-2 text-xs font-semibold text-white shadow-[0_0_16px_rgba(99,102,241,0.35)] hover:from-indigo-400 hover:to-violet-500"
          >
            <TrendingUp className="h-3.5 w-3.5" />
            View My Activity <ArrowRight className="h-3.5 w-3.5" />
          </Link>
        </div>
      </Card>
    </section>
  );
}
