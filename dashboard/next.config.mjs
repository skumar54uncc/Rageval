/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  // Allow importing/reading synced eval assets without remote image hosts
  images: { unoptimized: true },
};

export default nextConfig;
