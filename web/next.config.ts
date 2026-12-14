import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // Every page here is live, runtime dashboard data (stats, graphs, SSE feeds) —
  // nothing should be statically prerendered or cached, so these experimental
  // Cache Components / PPR features (which assume a mostly-static app) are off.
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;
