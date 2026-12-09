import type { NextConfig } from "next";

// Static SPA export: `npm run build` writes ./out, which any static host (Vercel, Render
// static site, Netlify, S3) can serve. All data is fetched in the browser from the LiftLine API.
// NEXT_PUBLIC_BASE_PATH lets it live in a sub-folder, e.g. "/LiftLine" on GitHub Pages.
const basePath = process.env.NEXT_PUBLIC_BASE_PATH?.replace(/\/$/, "") || undefined;

const nextConfig: NextConfig = {
  output: "export",
  basePath,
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
