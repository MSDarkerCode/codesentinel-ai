import path from "node:path";
import type { NextConfig } from "next";

const config: NextConfig = {
  reactStrictMode: true,
  poweredByHeader: false,
  // Monorepo: trace files from the repository root so workspace packages resolve.
  outputFileTracingRoot: path.join(import.meta.dirname, "../.."),
};

export default config;
