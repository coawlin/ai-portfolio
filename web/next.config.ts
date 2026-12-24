import type { NextConfig } from "next";

const API_URL = process.env.API_URL;

const config: NextConfig = {
  output: "standalone",
  // With API_URL set, proxy /api/* to the FastAPI backend. "beforeFiles" runs ahead of app/api routes,
  // so the mock in app/api/chat is only served when no backend is configured.
  async rewrites() {
    return API_URL ? { beforeFiles: [{ source: "/api/:path*", destination: `${API_URL}/api/:path*` }] } : [];
  },
};

export default config;
