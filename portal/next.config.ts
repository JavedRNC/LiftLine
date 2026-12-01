import type { NextConfig } from "next";

// Static SPA export: `npm run build` writes ./out, which any static host (Vercel, Render
// static site, Netlify, S3) can serve. All data is fetched in the browser from the LiftLine API.
const nextConfig: NextConfig = {
  output: "export",
  trailingSlash: true,
  images: { unoptimized: true },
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
