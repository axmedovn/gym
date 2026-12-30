'use client';
import Link from 'next/link';
import { usePathname, useRouter } from 'next/navigation';
import { useEffect, useState, type FormEvent } from 'react';
import {
  Dumbbell, LayoutDashboard, Users, Tv2,
  Tag, LogOut, Menu, X, Sun, Moon, Globe, Wallet, BookOpen,
  KeyRound, Loader2,
} from 'lucide-react';
import { Admin } from '@/lib/types';
import { useLanguage, localizeApiError } from '@/lib/i18n';
import { api } from '@/lib/api';

export default function DashboardLayout({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const { t, lang, toggleLang } = useLanguage();
  const [admin, setAdmin] = useState<Admin | null>(null);
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [dark, setDark] = useState(false);
  const [pwOpen, setPwOpen] = useState(false);
  const [pwForm, setPwForm] = useState({ current_password: '', new_password: '', confirm: '' });
  const [pwLoading, setPwLoading] = useState(false);
  const [pwError, setPwError] = useState('');
  const [pwSuccess, setPwSuccess] = useState('');

  const NAV = [
    { href: '/',            label: t('nav.dashboard'),   icon: LayoutDashboard },
    { href: '/live',        label: t('nav.live'),        icon: Tv2 },
    { href: '/members',     label: t('nav.members'),     icon: Users },
    { href: '/history',     label: t('nav.history'),     icon: BookOpen },
    { href: '/tariffs',     label: t('nav.tariffs'),     icon: Tag },
  ];
  if (admin?.role === 'OWNER') {
    NAV.push({ href: '/profit', label: t('nav.profit'), icon: Wallet });
  }

  useEffect(() => {
    const stored = localStorage.getItem('gym_admin');
    const token  = localStorage.getItem('gym_token');
    const theme  = localStorage.getItem('gym_theme') || 'light';
    if (!token) { router.push('/login'); return; }
    if (stored) setAdmin(JSON.parse(stored));
    setDark(theme === 'dark');
  }, [router]);

  const toggleTheme = () => {
    const next = !dark;
    setDark(next);
    document.documentElement.classList.toggle('dark', next);
    localStorage.setItem('gym_theme', next ? 'dark' : 'light');
  };

  const logout = () => {
    localStorage.removeItem('gym_token');
    localStorage.removeItem('gym_admin');
    router.push('/login');
  };

  const openPasswordModal = () => {
    setPwForm({ current_password: '', new_password: '', confirm: '' });
    setPwError('');
    setPwSuccess('');
    setPwOpen(true);
  };

  const changePassword = async (e: FormEvent) => {
    e.preventDefault();
    setPwError('');
    setPwSuccess('');
    if (pwForm.new_password.length < 8) {
      setPwError(t('layout.passwordMinError'));
      return;
    }
    if (pwForm.new_password !== pwForm.confirm) {
      setPwError(t('layout.passwordMismatch'));
      return;
    }
    if (pwForm.new_password === pwForm.current_password) {
      setPwError(t('layout.passwordSame'));
      return;
    }
    setPwLoading(true);
    try {
      await api.post('/auth/change-password', {
        current_password: pwForm.current_password,
        new_password: pwForm.new_password,
      });
      setPwSuccess(t('layout.passwordSuccess'));
      setPwForm({ current_password: '', new_password: '', confirm: '' });
    } catch (err: unknown) {
      const error = err as { response?: { data?: { detail?: string } } };
      setPwError(localizeApiError(error.response?.data?.detail, lang, t('layout.passwordError')));
    } finally {
      setPwLoading(false);
    }
  };

  return (
    <div className="flex h-screen overflow-hidden bg-background">
      {/* Sidebar */}
      <aside
        className={`fixed inset-y-0 left-0 z-50 w-64 bg-card border-r border-border flex flex-col
          transform transition-transform duration-200 ease-in-out
          lg:relative lg:translate-x-0 ${sidebarOpen ? 'translate-x-0' : '-translate-x-full'}`}
      >
        {/* Logo */}
        <div className="flex items-center gap-3 px-6 py-5 border-b border-border">
          <div className="w-9 h-9 rounded-xl bg-primary/10 flex items-center justify-center">
            <Dumbbell className="text-primary" size={20} />
          </div>
          <div>
            <p className="font-bold text-sm tracking-tight">GymSystem</p>
            <p className="text-xs text-muted-foreground">v1.0</p>
          </div>
        </div>

        {/* Nav links */}
        <nav className="flex-1 py-4 px-3 space-y-0.5 overflow-y-auto">
          {NAV.map(({ href, label, icon: Icon }) => {
            const active = pathname === href || (href !== '/' && pathname.startsWith(href));
            return (
              <Link
                key={href}
                href={href}
                onClick={() => setSidebarOpen(false)}
                className={`flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium
                  transition-all duration-150 ${
                  active
                    ? 'bg-primary/10 text-primary'
                    : 'text-muted-foreground hover:bg-accent hover:text-foreground'
                }`}
              >
                <Icon size={17} />
                {label}
              </Link>
            );
          })}
        </nav>

        {/* User + logout */}
        <div className="p-4 border-t border-border space-y-2">
          {admin && (
            <div className="flex items-center gap-3 px-1 py-1">
              <div className="w-8 h-8 rounded-full bg-primary/10 flex items-center justify-center text-xs font-bold text-primary shrink-0">
                {admin.full_name.charAt(0).toUpperCase()}
              </div>
              <div className="flex-1 min-w-0">
                <p className="text-sm font-medium truncate">{admin.full_name}</p>
                <p className="text-xs text-muted-foreground">{admin.role === 'OWNER' ? t('layout.roleOwner') : t('layout.roleReceptionist')}</p>
              </div>
            </div>
          )}
          <button
            onClick={openPasswordModal}
            className="w-full flex items-center gap-2 px-3 py-2 rounded-lg text-sm
              text-muted-foreground hover:bg-accent hover:text-foreground
              transition-colors duration-150"
          >
            <KeyRound size={15} /> {t('layout.changePassword')}
          </button>
          <button
            onClick={logout}
            className="w-full flex items-center gap-2 px-3 py-2 rounded-lg text-sm
              text-muted-foreground hover:bg-destructive/10 hover:text-destructive
              transition-colors duration-150"
          >
            <LogOut size={15} /> {t('nav.logout')}
          </button>
        </div>
      </aside>


      {/* Mobile overlay */}
      {sidebarOpen && (
        <div
          className="fixed inset-0 z-40 bg-black/50 backdrop-blur-sm lg:hidden"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      {/* Main area */}
      <div className="flex-1 flex flex-col overflow-hidden min-w-0">
        {/* Top bar */}
        <header className="h-14 flex items-center justify-between px-4 border-b border-border bg-card/80 backdrop-blur-sm lg:px-6 shrink-0 lg:justify-end">
          <button
            className="lg:hidden p-1.5 rounded-md hover:bg-accent transition-colors"
            onClick={() => setSidebarOpen(!sidebarOpen)}
          >
            {sidebarOpen ? <X size={20} /> : <Menu size={20} />}
          </button>

          <div className="flex items-center gap-6">
            {/* Lang & Theme toggles */}
            <div className="flex items-center gap-2">
              <button
                onClick={toggleLang}
                className="p-2 flex items-center gap-1.5 rounded-lg hover:bg-accent transition-colors text-muted-foreground hover:text-foreground text-xs font-bold uppercase tracking-wider"
                title={t('lang.switch')}
              >
                <Globe size={18} />
                {lang}
              </button>
              <button
                onClick={toggleTheme}
                className="p-2 rounded-lg hover:bg-accent transition-colors text-muted-foreground hover:text-foreground"
                title={dark ? t('theme.light') : t('theme.dark')}
              >
                {dark ? <Sun size={18} /> : <Moon size={18} />}
              </button>
            </div>

            {admin && (
              <span className="text-sm font-medium text-foreground hidden sm:block border-l border-border pl-6">
                {admin.full_name}
              </span>
            )}
          </div>
        </header>

        <main className="flex-1 overflow-y-auto p-4 lg:p-6">
          <div className="page-enter">{children}</div>
        </main>
      </div>

      {/* Change password modal */}
      {pwOpen && (
        <div
          className="fixed inset-0 z-[60] flex items-center justify-center bg-black/50 p-4 backdrop-blur-sm"
          onClick={() => setPwOpen(false)}
        >
          <div
            className="w-full max-w-md rounded-2xl border border-border bg-card p-6 shadow-xl"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center justify-between mb-5">
              <div className="flex items-center gap-2">
                <KeyRound size={18} className="text-primary" />
                <h2 className="text-lg font-semibold">{t('layout.changePassword')}</h2>
              </div>
              <button
                type="button"
                onClick={() => setPwOpen(false)}
                className="p-1 rounded-md text-muted-foreground hover:bg-accent hover:text-foreground transition-colors"
              >
                <X size={18} />
              </button>
            </div>

            <form onSubmit={changePassword} className="space-y-4">
              <div className="space-y-1.5">
                <label className="text-sm font-medium" htmlFor="pw-current">{t('layout.currentPassword')}</label>
                <input
                  id="pw-current"
                  type="password"
                  autoComplete="current-password"
                  required
                  value={pwForm.current_password}
                  onChange={(e) => setPwForm((f) => ({ ...f, current_password: e.target.value }))}
                  className="w-full rounded-lg border border-border bg-background px-3 py-2 text-sm outline-none focus:ring-2 focus:ring-primary/30"
                />
              </div>
              <div className="space-y-1.5">
                <label className="text-sm font-medium" htmlFor="pw-new">{t('layout.newPassword')}</label>
                <input
                  id="pw-new"
                  type="password"
                  autoComplete="new-password"
                  required
                  minLength={8}
                  value={pwForm.new_password}
                  onChange={(e) => setPwForm((f) => ({ ...f, new_password: e.target.value }))}
                  className="w-full rounded-lg border border-border bg-background px-3 py-2 text-sm outline-none focus:ring-2 focus:ring-primary/30"
                />
                <p className="text-xs text-muted-foreground">{t('layout.passwordHint')}</p>
              </div>
              <div className="space-y-1.5">
                <label className="text-sm font-medium" htmlFor="pw-confirm">{t('layout.confirmPassword')}</label>
                <input
                  id="pw-confirm"
                  type="password"
                  autoComplete="new-password"
                  required
                  value={pwForm.confirm}
                  onChange={(e) => setPwForm((f) => ({ ...f, confirm: e.target.value }))}
                  className="w-full rounded-lg border border-border bg-background px-3 py-2 text-sm outline-none focus:ring-2 focus:ring-primary/30"
                />
              </div>

              {pwError && <p className="text-sm text-destructive">{pwError}</p>}
              {pwSuccess && <p className="text-sm text-emerald-600 dark:text-emerald-400">{pwSuccess}</p>}

              <div className="flex justify-end gap-2 pt-1">
                <button
                  type="button"
                  onClick={() => setPwOpen(false)}
                  className="px-4 py-2 rounded-lg border border-border text-sm font-medium hover:bg-muted transition-colors"
                >
                  {t('general.close')}
                </button>
                <button
                  type="submit"
                  disabled={pwLoading}
                  className="flex items-center gap-2 px-4 py-2 rounded-lg bg-primary text-primary-foreground text-sm font-medium hover:bg-primary/90 transition-colors disabled:opacity-50"
                >
                  {pwLoading && <Loader2 size={14} className="animate-spin" />}
                  {t('general.save')}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

    </div>
  );
}
