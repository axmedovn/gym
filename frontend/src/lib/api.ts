import axios from 'axios';

// In normal LAN/production use the API is reached through the Next.js
// rewrites in next.config.mjs.  That keeps the browser on a single origin and
// makes the same build work on localhost and on a phone at http://<lan-ip>:3000.
// A real external API URL can still be supplied through NEXT_PUBLIC_API_URL.
const ENV_API_BASE = (process.env.NEXT_PUBLIC_API_URL || '').replace(/\/+$/, '');
const LOCAL_API_HOST = /^https?:\/\/(localhost|127\.0\.0\.1)(:\d+)?$/i;
const API_BASE = ENV_API_BASE && !LOCAL_API_HOST.test(ENV_API_BASE) ? ENV_API_BASE : '';

export const api = axios.create({
  baseURL: `${API_BASE}/api/v1`,
  withCredentials: false,
});

// Attach token
api.interceptors.request.use((config) => {
  if (typeof window !== 'undefined') {
    const token = localStorage.getItem('gym_token');
    if (token) config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

// Auto redirect on 401
api.interceptors.response.use(
  (r) => r,
  (error) => {
    if (error.response?.status === 401 && typeof window !== 'undefined') {
      localStorage.removeItem('gym_token');
      localStorage.removeItem('gym_admin');
      const path = window.location.pathname;
      // A failed sign-in on the login page must keep the page (and its error
      // message) instead of reloading the same route.
      if (path !== '/login' && path !== '/login/') {
        window.location.href = '/login';
      }
    }
    return Promise.reject(error);
  }
);

export const API_BASE_URL = API_BASE;
