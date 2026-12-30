import type { MetadataRoute } from 'next';

// Served as /manifest.webmanifest.  Combined with HTTPS this lets Android
// Chrome install the dashboard as a standalone home-screen app (no APK build).
export default function manifest(): MetadataRoute.Manifest {
  return {
    name: 'Gym Management',
    short_name: 'Gym',
    description: 'Manage members and subscriptions',
    start_url: '/',
    scope: '/',
    display: 'standalone',
    background_color: '#ffffff',
    theme_color: '#0f172a',
    lang: 'en',
    icons: [
      {
        src: '/icon.svg',
        sizes: 'any',
        type: 'image/svg+xml',
        purpose: 'any',
      },
    ],
  };
}
