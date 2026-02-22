import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // Required for Docker multi-stage builds (copies minimal server output)
  output: "standalone",
};

export default nextConfig;
