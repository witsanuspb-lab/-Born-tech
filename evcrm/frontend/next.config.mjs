// In production Caddy routes /api/* and /admin/api/* to the API before Next sees them.
// These rewrites make `npm run dev` work without Caddy.
const API = process.env.API_INTERNAL_URL || "http://localhost:8000";

/** @type {import('next').NextConfig} */
const nextConfig = {
  output: "standalone",
  async rewrites() {
    return [
      { source: "/api/:path*", destination: `${API}/:path*` },
      { source: "/admin/api/:path*", destination: `${API}/admin/:path*` },
    ];
  },
};

export default nextConfig;
