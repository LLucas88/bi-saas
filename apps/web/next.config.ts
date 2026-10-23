import type { NextConfig } from "next";
const config: NextConfig = {
  output: "standalone",
  poweredByHeader: false,
  distDir: process.env.BI_NEXT_DIST_DIR || ".next",
  transpilePackages: ["@bi/ui", "@bi/contracts"],
};
export default config;
