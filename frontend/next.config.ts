import type { NextConfig } from "next";

const api = process.env.API_URL ?? "http://127.0.0.1:8014";

const nextConfig: NextConfig = {
  // One origin for the browser, so the login cookie needs no exceptions.
  async rewrites() {
    // Agents sign in and call the connector at the same address as the app.
    return [
      "/api/:path*",
      "/mcp",
      "/llms.txt",
      "/skill.md",
      "/oauth/:path*",
      "/.well-known/oauth-protected-resource/:path*",
      "/.well-known/oauth-authorization-server/:path*",
    ].map((source) => ({ source, destination: `${api}${source}` }));
  },
  async headers() {
    // Nobody may put the page where people let an agent in inside their own.
    return [
      {
        source: "/:path*",
        headers: [
          {
            key: "Content-Security-Policy",
            value: "frame-ancestors 'none'",
          },
          { key: "X-Content-Type-Options", value: "nosniff" },
        ],
      },
    ];
  },
};

export default nextConfig;
