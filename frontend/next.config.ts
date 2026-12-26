import type { NextConfig } from "next";

const rawApiUrl = (
  process.env.BACKEND_INTERNAL_URL ||
  process.env.NEXT_PUBLIC_API_URL ||
  ""
)
  .trim()
  .replace(/\/+$/, "");

const proxyApiTarget =
  rawApiUrl && !rawApiUrl.includes("api.autoapplyagent.tech")
    ? rawApiUrl
    : process.env.VERCEL || rawApiUrl.includes("autoapplyagent.tech")
      ? "https://autonomous-job-agent-api.vercel.app/api/v1"
      : "http://127.0.0.1:8000/api/v1";

const nextConfig: NextConfig = {
  reactStrictMode: true,
  async rewrites() {
    return [
      {
        source: "/api/v1/:path*",
        destination: `${proxyApiTarget}/:path*`,
      },
    ];
  },
};

export default nextConfig;
