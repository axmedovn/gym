/** @type {import('next').NextConfig} */
const API_INTERNAL_URL = (process.env.API_INTERNAL_URL || 'http://127.0.0.1:8000').replace(/\/+$/, '');
// Two deployment shapes are supported:
//   * Render free (this repo's root Dockerfile): STATIC_EXPORT=1, the export is
//     served by FastAPI on one origin, so no rewrites are needed.
//   * Oracle/VPS + docker-compose: the normal Next.js server keeps the /api
//     rewrites and talks to the backend container.
const staticExport = process.env.STATIC_EXPORT === '1';

const nextConfig = {
  ...(staticExport
    ? {
        output: 'export',
        // Emit `members/index.html`; Starlette's StaticFiles only serves that
        // form for extensionless URLs.
        trailingSlash: true,
      }
    : {}),
  distDir: process.env.NEXT_DIST_DIR || '.next',
  ...(staticExport
    ? {}
    : {
        async rewrites() {
          return [
            { source: '/api/v1/:path*', destination: `${API_INTERNAL_URL}/api/v1/:path*` },
            { source: '/static/:path*', destination: `${API_INTERNAL_URL}/static/:path*` },
          ];
        },
      }),
};
export default nextConfig;
