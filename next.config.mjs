// @ts-check

/** @type {import("next").NextConfig} */
const nextConfig = {
  // No Next.js "N" badge over the showroom while developing.
  devIndicators: false,
  experimental: {
    agentFeedback: true,
    // Admin forms upload photos through server actions (up to 10 MB each, a handful at a time).
    // Both limits must allow it: the proxy (proxy.ts guards /admin) otherwise cuts bodies at 10 MB.
    serverActions: { bodySizeLimit: "60mb" },
    proxyClientMaxBodySize: "60mb",
  },
  cacheComponents: true,
  partialPrefetching: true,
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
