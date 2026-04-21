/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: false,
  // Required for react-leaflet SSR avoidance
  webpack: (config) => {
    config.resolve.fallback = { fs: false };
    return config;
  },
}

module.exports = nextConfig
