/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  // separate build dirs: `next build` (production) and `next dev` never
  // overwrite each other's chunks — fixes "Cannot find module './N.js'" on dev
  distDir: process.env.NODE_ENV === "production" ? ".next" : ".next-dev",
  // the SPA is fully client-side; FastAPI stays the single API at /api/*
  async rewrites() {
    const upstream = process.env.API_UPSTREAM || "http://localhost:8000"
    return [
      { source: "/api/:path*", destination: `${upstream}/api/:path*` },
      { source: "/metrics", destination: `${upstream}/metrics` },
    ]
  },
}

export default nextConfig
