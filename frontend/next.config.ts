import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // Required for Docker multi-stage builds (copies minimal server output)
  output: "standalone",

  // `next dev` also listens on the machine's LAN address and warns when a
  // request arrives from it. Allow localhost and the private RFC1918 ranges
  // so opening the dev server from a phone or another machine on the same
  // network works without the warning. Dev-only — it has no effect on a
  // production build.
  allowedDevOrigins: [
    "localhost",
    "127.0.0.1",
    "*.local",
    "10.0.0.0/8",
    "172.16.0.0/12",
    "192.168.0.0/16",
  ],
};

export default nextConfig;
