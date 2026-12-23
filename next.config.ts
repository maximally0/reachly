import type { NextConfig } from "next";

const dev = process.env.NODE_ENV === "development";
const nextConfig: NextConfig = {
  // Pack the same app into Docker and the desktop executable.
  ...(dev
    ? {
        async rewrites() {
          return [
            {
              source: "/api/:path*",
              destination: "http://127.0.0.1:7788/api/:path*",
            },
          ];
        },
      }
    : { output: "export" as const, trailingSlash: true }),
  images: { unoptimized: true },
  devIndicators: false,
  turbopack: {
    root: process.cwd(),
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};
export default nextConfig;
