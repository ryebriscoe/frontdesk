import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // The live site is plain files in S3 behind CloudFront, with no server (DESIGN 17).
  output: "export",
  // Our own AGENTS.md is the only instructions file. Stop Next.js writing another.
  agentRules: false,
  experimental: { agentUpgrade: false },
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
