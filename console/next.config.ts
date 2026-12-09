import path from "node:path";
import type { NextConfig } from "next";

const root = path.join(__dirname); // pin the workspace root; a stray lockfile in $HOME confuses detection

const nextConfig: NextConfig = {
  outputFileTracingRoot: root,
  cacheComponents: true,
  partialPrefetching: true,
  turbopack: {
    root,
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;
