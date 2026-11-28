/** @type {import('next').NextConfig} */
const nextConfig = {
  // Pages stay statically generated at build time. API routes need a server
  // runtime, so this is no longer a pure static export.
  images: {
    unoptimized: true
  },
  trailingSlash: true,
  basePath: '',
  // Ensure vote APIs can read the published official scores at runtime.
  experimental: {
    outputFileTracingIncludes: {
      '/api/vote': ['./public/data/latest.json'],
      '/api/pilot-score': ['./public/data/latest.json'],
      '/api/vote/route': ['./public/data/latest.json'],
      '/api/pilot-score/route': ['./public/data/latest.json'],
    },
  },
}

module.exports = nextConfig
