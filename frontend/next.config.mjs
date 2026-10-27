/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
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
