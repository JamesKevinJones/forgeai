import type { NextConfig } from "next";

/*
  Static export for GitHub Pages. The site lives at jameskevinjones.github.io/forgeai, so
  every route and asset is prefixed with /forgeai. NEXT_PUBLIC_BASE_PATH="" serves it from
  the root for local preview of `out/`.
*/
const basePath = process.env.NEXT_PUBLIC_BASE_PATH ?? "/forgeai";

const nextConfig: NextConfig = {
  output: "export",
  basePath,
  trailingSlash: true,
  images: { unoptimized: true },
  // Pin the workspace root: the site sits inside the Python repo, and a stray lockfile in a
  // parent folder would otherwise be picked as the root.
  turbopack: { root: __dirname },
};

export default nextConfig;
