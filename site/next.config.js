/** @type {import('next').NextConfig} */
const nextConfig = {
  // Pages stay statically generated at build time. API routes need a server
  // runtime, so this is no longer a pure static export.
  images: {
    unoptimized: true
  },
  trailingSlash: true,
  basePath: '',
}

module.exports = nextConfig
