'use client';
import { useEffect, useState, useCallback, Suspense } from 'react';
import { useRouter, useSearchParams } from 'next/navigation';
import { api } from '@/lib/api';
import { useLanguage } from '@/lib/i18n';
import { Member, Subscription, Tariff, AccessLog } from '@/lib/types';
import {
  ArrowLeft, Loader2, User, Snowflake, Plus, Edit, Trash2,
  Calendar, Phone, Activity, CreditCard, Clock, Zap,
  ShieldCheck, ShieldAlert, Wallet, CheckCircle2, XCircle,
  RotateCcw, AlertCircle, Search, BookOpen, LogIn, LogOut,
  Camera, Upload, X,
} from 'lucide-react';
import { getStatusColor, formatDate, todayTashkent } from '@/lib/utils';
import { API_BASE_URL } from '@/lib/api';
import { Portal } from '@/components/portal';
import { WebcamCapture } from '@/components/webcam-capture';

// ─── Event config map ───────────────────────────────────────────────
const EVENT_CONFIG: Record<string, { label: string; icon: React.ReactNode; color: string; bg: string; category: string }> = {
  FACE_VERIFIED:         { label: 'Yuz orqali kirdi',           icon: <LogIn size={15} />,       color: 'text-green-600',   bg: 'bg-green-500/12',   category: 'kirish' },
  MANUAL_BUTTON:         { label: "Turniket qo'lda ochildi",    icon: <ShieldCheck size={15} />,  color: 'text-amber-600',   bg: 'bg-amber-500/12',   category: 'kirish' },
  DENIED_EXPIRED:        { label: 'Kirish rad – muddat tugagan', icon: <ShieldAlert size={15} />, color: 'text-red-600',     bg: 'bg-red-500/12',     category: 'kirish' },
  DENIED_UNKNOWN:        { label: "Kirish rad – noma'lum",      icon: <ShieldAlert size={15} />, color: 'text-red-600',     bg: 'bg-red-500/12',     category: 'kirish' },
  SUBSCRIPTION_CREATED:  { label: "Obuna qo'shildi",            icon: <CreditCard size={15} />,  color: 'text-blue-600',    bg: 'bg-blue-500/12',    category: 'obuna' },
  SUBSCRIPTION_DELETED:  { label: "Obuna o'chirildi",           icon: <Trash2 size={15} />,      color: 'text-rose-600',    bg: 'bg-rose-500/12',    category: 'obuna' },
  SUBSCRIPTION_UPDATED:  { label: 'Obuna tahrirlandi',          icon: <Edit size={15} />,        color: 'text-orange-600',  bg: 'bg-orange-500/12',  category: 'obuna' },
  SUBSCRIPTION_FROZEN:   { label: 'Obuna muzlatildi',           icon: <Snowflake size={15} />,   color: 'text-sky-600',     bg: 'bg-sky-500/12',     category: 'obuna' },
  SUBSCRIPTION_UNFROZEN: { label: 'Muzlatish bekor qilindi',    icon: <RotateCcw size={15} />,   color: 'text-teal-600',    bg: 'bg-teal-500/12',    category: 'obuna' },
  MANUAL_VISIT_ADD:      { label: "Tashrif qo'lda qo'shildi",   icon: <Plus size={15} />,        color: 'text-violet-600',  bg: 'bg-violet-500/12',  category: 'admin' },
  MEMBER_CREATED:        { label: "A'zo qo'shildi",             icon: <User size={15} />,        color: 'text-emerald-600', bg: 'bg-emerald-500/12', category: 'admin' },
  MEMBER_UPDATED:        { label: "Ma'lumotlar tahrirlandi",     icon: <Edit size={15} />,        color: 'text-orange-600',  bg: 'bg-orange-500/12',  category: 'admin' },
  MEMBER_BLOCKED:        { label: "Mijoz bloklandi",             icon: <ShieldAlert size={15} />, color: 'text-red-600',     bg: 'bg-red-500/12',     category: 'admin' },
  MEMBER_UNBLOCKED:      { label: "Blok olib tashlandi",          icon: <ShieldCheck size={15} />, color: 'text-green-600',   bg: 'bg-green-500/12',   category: 'admin' },
  MEMBER_DELETED:        { label: "A'zo o'chirildi",            icon: <Trash2 size={15} />,      color: 'text-red-700',     bg: 'bg-red-700/12',     category: 'admin' },
  AUTO_CHECKOUT:         { label: 'Avtomatik chiqarildi',       icon: <LogOut size={15} />,      color: 'text-blue-600',    bg: 'bg-blue-500/12',    category: 'kirish' },
  MANUAL_CHECKOUT:       { label: "Qo'lda chiqarildi",          icon: <LogOut size={15} />,      color: 'text-blue-600',    bg: 'bg-blue-500/12',    category: 'kirish' },
};

const CATEGORIES = [
  { key: 'all',    label: 'Barchasi' },
  { key: 'kirish', label: '🚪 Kirish / Chiqish' },
  { key: 'obuna',  label: '📋 Obuna' },
  { key: 'admin',  label: '⚙️ Admin amallari' },
];

function HistoryTabSection({ logs }: { logs: AccessLog[] }) {
  const [search, setSearch] = useState('');
  const [cat, setCat] = useState('all');

  const getCfg = (et: string, direction?: string) => {
    // A face scan is not always an entry — record exits with their own label.
    if (et === 'FACE_VERIFIED' && direction === 'OUT') {
      return {
        label: 'Yuz orqali chiqdi',
        icon: <LogOut size={15} />,
        color: 'text-blue-600',
        bg: 'bg-blue-500/12',
        category: 'kirish',
      };
    }
    return EVENT_CONFIG[et] ?? {
      label: et, icon: <Activity size={15} />, color: 'text-muted-foreground', bg: 'bg-muted', category: 'other',
    };
  };

  const filtered = logs.filter(log => {
    const cfg = getCfg(log.event_type, log.direction);
    if (cat !== 'all' && cfg.category !== cat) return false;
    if (search) {
      const q = search.toLowerCase();
      return (
        log.event_type.toLowerCase().includes(q) ||
        cfg.label.toLowerCase().includes(q) ||
        (log.note?.toLowerCase().includes(q) ?? false) ||
        (log.admin_name?.toLowerCase().includes(q) ?? false)
      );
    }
    return true;
  });

  return (
    <div className="bg-card border border-border rounded-2xl shadow-sm overflow-hidden">
      {/* Header */}
      <div className="p-5 border-b border-border flex items-center justify-between flex-wrap gap-3">
        <div className="flex items-center gap-2">
          <BookOpen size={18} className="text-primary" />
          <h2 className="font-bold">Tarix</h2>
          <span className="text-xs bg-primary/10 text-primary px-2 py-0.5 rounded-full">{filtered.length}</span>
        </div>
        {/* Search */}
        <div className="flex items-center gap-2 bg-muted rounded-xl px-3 py-1.5 text-sm">
          <Search size={14} className="text-muted-foreground" />
          <input
            type="text"
            placeholder="Qidirish..."
            value={search}
            onChange={e => setSearch(e.target.value)}
            className="bg-transparent outline-none w-40 text-sm placeholder:text-muted-foreground"
          />
        </div>
      </div>

      {/* Category filters */}
      <div className="flex items-center gap-2 px-5 py-3 border-b border-border overflow-x-auto">
        {CATEGORIES.map(c => (
          <button
            key={c.key}
            onClick={() => setCat(c.key)}
            className={`shrink-0 text-xs px-3 py-1.5 rounded-lg font-medium transition-colors ${
              cat === c.key ? 'bg-primary text-primary-foreground' : 'bg-muted text-muted-foreground hover:bg-muted/80'
            }`}
          >
            {c.label}
          </button>
        ))}
      </div>

      {/* Timeline */}
      {filtered.length === 0 ? (
        <div className="text-center py-16 text-muted-foreground flex flex-col items-center gap-3">
          <BookOpen size={36} className="opacity-15" />
          <p className="text-sm">Hech narsa topilmadi</p>
        </div>
      ) : (
        <div className="relative">
          {/* Vertical line */}
          <div className="absolute left-[36px] top-0 bottom-0 w-px bg-border" />

          <div className="divide-y divide-border/50">
            {filtered.map((log, idx) => {
              const cfg = getCfg(log.event_type, log.direction);
              const dt = new Date(log.timestamp);
              const isFirst = idx === 0;
              const prevLog = idx > 0 ? filtered[idx - 1] : null;
              const showDate = !prevLog || new Date(prevLog.timestamp).toDateString() !== dt.toDateString();

              return (
                <div key={log.id}>
                  {/* Date separator */}
                  {showDate && (
                    <div className="flex items-center gap-3 px-4 py-2 bg-muted/40">
                      <div className="w-[52px]" />
                      <span className="text-xs font-semibold text-muted-foreground uppercase tracking-wide">
                        {dt.toLocaleDateString('uz-UZ', { day: 'numeric', month: 'long', year: 'numeric' })}
                      </span>
                    </div>
                  )}

                  <div className="flex items-start gap-4 px-4 py-3.5 hover:bg-muted/20 transition-colors">
                    {/* Timeline dot */}
                    <div className={`relative z-10 w-9 h-9 shrink-0 rounded-full flex items-center justify-center ${cfg.bg} ${cfg.color}`}>
                      {cfg.icon}
                    </div>

                    {/* Content */}
                    <div className="flex-1 min-w-0 pt-0.5">
                      <div className="flex items-start justify-between gap-2">
                        <div>
                          <p className={`font-semibold text-sm ${cfg.color}`}>{cfg.label}</p>
                          <div className="flex flex-wrap items-center gap-x-3 gap-y-1 mt-1">
                            {log.admin_name && (
                              <span className="flex items-center gap-1 text-xs text-muted-foreground">
                                <User size={11} /> {log.admin_name}
                              </span>
                            )}
                            {log.note && (
                              <span className="text-xs text-muted-foreground italic">
                                {log.note}
                              </span>
                            )}
                          </div>
                        </div>
                        <div className="text-right shrink-0">
                          <p className="text-xs font-medium text-muted-foreground">
                            {dt.toLocaleTimeString('uz-UZ', { hour: '2-digit', minute: '2-digit' })}
                          </p>
                        </div>
                      </div>
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
}



export default function MemberDetailPage() {
  // The app is exported as static files (free hosting), so dynamic segments
  // are not available.  The member id travels as ?id=... instead.
  return (
    <Suspense fallback={<div className="p-8 text-sm text-muted-foreground">Yuklanmoqda…</div>}>
      <MemberDetailContent />
    </Suspense>
  );
}

function MemberDetailContent() {
  const searchParams = useSearchParams();
  const id = searchParams.get('id') || '';
  const router = useRouter();
  const { t } = useLanguage();

  const [member, setMember] = useState<Member | null>(null);
  const [subs, setSubs] = useState<Subscription[]>([]);
  const [tariffs, setTariffs] = useState<Tariff[]>([]);
  const [logs, setLogs] = useState<AccessLog[]>([]);
  const [loading, setLoading] = useState(true);

  // Modal states
  const [showSubModal, setShowSubModal] = useState(false);
  const [editSubId, setEditSubId] = useState<string | null>(null);
  const [showFreezeModal, setShowFreezeModal] = useState(false);
  const [showVisitsModal, setShowVisitsModal] = useState(false);
  const [showEditModal, setShowEditModal] = useState(false);
  const [showDeleteSubConfirm, setShowDeleteSubConfirm] = useState<string | null>(null);
  const [selectedSub, setSelectedSub] = useState<string>('');

  // Form states
  const [subForm, setSubForm] = useState({ tariff_id: '', start_date: todayTashkent(), payment_method: 'CASH' });
  const [freezeForm, setFreezeForm] = useState({ start_date: todayTashkent(), end_date: '' });
  const [visitsForm, setVisitsForm] = useState({ visits: 1, note: '' });
  const [editForm, setEditForm] = useState({ full_name: '', phone: '', status: '' });
  const [editPhotoFile, setEditPhotoFile] = useState<File | null>(null);
  const [editPreview, setEditPreview] = useState<string | null>(null);
  const [editUseWebcam, setEditUseWebcam] = useState(false);
  const [submitting, setSubmitting] = useState(false);

  const [activeTab, setActiveTab] = useState<'subscriptions' | 'payments' | 'logs'>('subscriptions');

  const fetchData = useCallback(async () => {
    if (!id) {
      setLoading(false);
      return;
    }
    try {
      const [mRes, sRes, tRes, lRes] = await Promise.all([
        api.get(`/members/${id}`),
        api.get(`/subscriptions/member/${id}`),
        api.get('/tariffs/'),
        api.get(`/logs/?member_id=${id}&limit=50`),
      ]);
      setMember(mRes.data);
      setSubs(Array.isArray(sRes.data) ? sRes.data : []);
      setTariffs(Array.isArray(tRes.data) ? tRes.data : []);
      setLogs(Array.isArray(lRes.data) ? lRes.data : []);
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  }, [id]);

  useEffect(() => { fetchData(); }, [fetchData]);

  const todayStr = todayTashkent();
  const isCurrentSub = (sub: Subscription) =>
    sub.is_active
    && sub.start_date <= todayStr
    && sub.end_date >= todayStr
    // A visit-limited subscription with zero visits left no longer grants
    // access even if the scheduler has not deactivated it yet.
    && (sub.remaining_visits === null || sub.remaining_visits === undefined || sub.remaining_visits > 0);
  // A future (queued) subscription is active in the database but does not
  // grant access today, so it must not be presented as the current one.
  const activeSub = subs.find(isCurrentSub);
  const tariffObj = activeSub ? tariffs.find(t => t.id === activeSub.tariff_id) : null;
  const isVIP = tariffObj && Number(tariffObj.price) === 0;

  const formatPrice = (price?: string | number | null) => {
    if (price === null || price === undefined || price === '') return '—';
    const n = Number(price);
    if (isNaN(n)) return price;
    return n.toLocaleString('uz-UZ') + ' so\'m';
  };

  const handleDeleteMember = async () => {
    if (!window.confirm('Mijozni o\'chirishni tasdiqlaysizmi? Barcha ma\'lumotlar o\'chib ketadi.')) return;
    try {
      await api.delete(`/members/${id}`);
      router.push('/members');
    } catch {
      alert('Failed to delete member');
    }
  };

  const handleBlockMember = async () => {
    if (!window.confirm("Mijozni bloklashni tasdiqlaysizmi? Turniketdan kirish taqiqlanadi.")) return;
    try {
      const res = await api.post(`/members/${id}/block`);
      setMember(res.data);
    } catch (err: unknown) {
      const e = err as { response?: { data?: { detail?: string } } };
      alert(e.response?.data?.detail || "Bloklashda xatolik");
    }
  };

  const handleUnblockMember = async () => {
    if (!window.confirm("Mijozni blokdan chiqarishni tasdiqlaysizmi?")) return;
    try {
      const res = await api.post(`/members/${id}/unblock`);
      setMember(res.data);
    } catch (err: unknown) {
      const e = err as { response?: { data?: { detail?: string } } };
      alert(e.response?.data?.detail || "Blokdan chiqarishda xatolik");
    }
  };

  const handleAddSub = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    try {
      if (editSubId) {
        await api.patch(`/subscriptions/${editSubId}`, { ...subForm, member_id: id });
      } else {
        await api.post('/subscriptions', { ...subForm, member_id: id });
      }
      setShowSubModal(false);
      setEditSubId(null);
      setSubForm({ tariff_id: '', start_date: todayTashkent(), payment_method: 'CASH' });
      fetchData();
    } catch { alert('Obuna qo\'shishda xatolik'); }
    finally { setSubmitting(false); }
  };

  const handleDeleteSub = async (subId: string) => {
    setSubmitting(true);
    try {
      await api.delete(`/subscriptions/${subId}`);
      setShowDeleteSubConfirm(null);
      fetchData();
    } catch { alert('Obunani o\'chirishda xatolik'); }
    finally { setSubmitting(false); }
  };

  const handleFreeze = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    try {
      await api.post(`/subscriptions/${selectedSub}/freeze`, freezeForm);
      setShowFreezeModal(false);
      fetchData();
    } catch { alert('Muzlatishda xatolik'); }
    finally { setSubmitting(false); }
  };

  const handleUnfreeze = async (freezeId: string) => {
    try {
      await api.post(`/subscriptions/freeze/${freezeId}/unfreeze`, {});
      fetchData();
    } catch { alert('Eritishda xatolik'); }
  };

  const handleAddVisits = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    try {
      await api.post(`/subscriptions/${selectedSub}/add-visits`, visitsForm);
      setShowVisitsModal(false);
      fetchData();
    } catch { alert('Tashrif qo\'shishda xatolik'); }
    finally { setSubmitting(false); }
  };

  const handleEditFile = (f: File) => {
    setEditPhotoFile(f);
    setEditPreview(URL.createObjectURL(f));
  };

  const handleEditMember = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    try {
      await api.patch(`/members/${id}`, editForm);
      if (editPhotoFile) {
        const fd = new FormData();
        fd.append('photo', editPhotoFile);
        await api.post(`/members/${id}/photo`, fd, { headers: { 'Content-Type': 'multipart/form-data' } });
      }
      setShowEditModal(false);
      setEditPhotoFile(null);
      setEditPreview(null);
      fetchData();
    } catch { alert('Tahrirlashda xatolik'); }
    finally { setSubmitting(false); }
  };

  if (loading) return (
    <div className="flex h-[80vh] items-center justify-center gap-3">
      <div className="w-8 h-8 border-4 border-primary border-t-transparent rounded-full animate-spin" />
      <p className="text-muted-foreground animate-pulse">Yuklanmoqda...</p>
    </div>
  );
  if (!member) return <div className="p-8 text-center text-red-500">Mijoz topilmadi</div>;

  const statusColors: Record<string, string> = {
    ACTIVE: 'bg-green-500/15 text-green-600',
    FROZEN: 'bg-blue-500/15 text-blue-600',
    EXPIRED: 'bg-orange-500/15 text-orange-600',
    BLOCKED: 'bg-red-500/15 text-red-600',
  };
  const statusLabel: Record<string, string> = {
    ACTIVE: 'Faol', FROZEN: 'Muzlatilgan', EXPIRED: 'Tugagan', BLOCKED: 'Bloklangan',
  };

  return (
    <div className="max-w-6xl mx-auto space-y-6 pb-12 animate-in fade-in slide-in-from-bottom-4 duration-500 ease-out">

      {/* Header */}
      <div className="flex items-center justify-between flex-wrap gap-3">
        <button onClick={() => router.push('/members')} className="flex items-center gap-2 text-sm text-muted-foreground hover:text-foreground transition-colors">
          <ArrowLeft size={16} /> Mijozlarga qaytish
        </button>
        <div className="flex items-center gap-2 flex-wrap">
          <button
            onClick={() => { setEditForm({ full_name: member.full_name, phone: member.phone, status: member.status }); setShowEditModal(true); }}
            className="flex items-center gap-2 px-3 sm:px-4 py-2 text-sm border border-border rounded-xl hover:bg-muted transition-colors"
          >
            <Edit size={14} /> Tahrirlash
          </button>
          {member.status !== 'BLOCKED' ? (
            <button onClick={handleBlockMember} className="flex items-center gap-2 px-3 sm:px-4 py-2 text-sm bg-red-500/10 text-red-600 rounded-xl hover:bg-red-500/20 transition-colors">
              <ShieldAlert size={14} /> Bloklash
            </button>
          ) : (
            <button onClick={handleUnblockMember} className="flex items-center gap-2 px-3 sm:px-4 py-2 text-sm bg-green-500/10 text-green-600 rounded-xl hover:bg-green-500/20 transition-colors">
              <ShieldCheck size={14} /> Blokdan chiqarish
            </button>
          )}
          <button onClick={handleDeleteMember} className="flex items-center gap-2 px-3 sm:px-4 py-2 text-sm bg-destructive/10 text-destructive rounded-xl hover:bg-destructive/20 transition-colors">
            <Trash2 size={14} /> O'chirish
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">

        {/* LEFT: Profile Card */}
          <div className="space-y-4">
            <div className="bg-white rounded-xl shadow-sm border border-gray-100 overflow-hidden w-full dark:bg-card dark:border-border">
              {/* Blue Background Banner */}
              <div className="h-28 bg-blue-500 w-full relative">
                {isVIP && (
                  <span className="absolute top-3 right-3 bg-yellow-400 text-yellow-900 text-xs font-bold px-2 py-0.5 rounded-full shadow-sm">VIP</span>
                )}
              </div>
              
              {/* Overlapping Profile Picture */}
              <div className="flex justify-center -mt-12 relative z-10">
                <div className="w-24 h-24 bg-gray-50 rounded-2xl flex items-center justify-center border-4 border-white shadow-sm overflow-hidden dark:bg-muted dark:border-card">
                  {member.photo_url
                    ? <img src={`${API_BASE_URL}${member.photo_url}`} alt={member.full_name} className="w-full h-full object-cover" />
                    : <User className="w-10 h-10 text-gray-400" />}
                </div>
              </div>
  
              {/* Ensure the text below it has some top margin */}
              <div className="flex flex-col items-center mt-3 pb-6">
                {/* Name, ID, Badge - centered */}
              <div className="flex flex-col items-center text-center w-full mt-2 gap-2 px-4">
                <h1 className="text-xl font-bold leading-tight">{member.full_name}</h1>
                <p className="text-xs text-muted-foreground">ID: {member.device_user_id}</p>
                <span className={`inline-flex items-center gap-1.5 text-xs font-semibold px-2.5 py-1 rounded-full ${statusColors[member.status] || 'bg-muted text-foreground'}`}>
                  {statusLabel[member.status] || member.status}
                </span>
              </div>

              {/* Phone & Date — left-aligned with icons */}
              <div className="flex flex-col gap-2 mt-4 w-full px-4 items-start">
                <div className="flex items-center gap-3 text-muted-foreground text-sm">
                  <Phone className="w-4 h-4 shrink-0" />
                  <span>{member.phone}</span>
                </div>
                <div className="flex items-center gap-3 text-muted-foreground text-sm">
                  <Calendar className="w-4 h-4 shrink-0" />
                  <span>Qo'shilgan: {formatDate(member.created_at)}</span>
                </div>
              </div>
            </div>
          </div>

          {/* Active sub summary */}
          {activeSub && (
            <div className="bg-card border border-border rounded-2xl shadow-sm p-5 space-y-3">
              <h3 className="text-sm font-semibold text-muted-foreground uppercase tracking-wide">Faol obuna</h3>
              <div className="flex items-center gap-2">
                <CreditCard size={16} className="text-primary" />
                <span className="font-semibold">{activeSub.tariff_name || tariffObj?.name || '—'}</span>
              </div>
              <div className="flex items-center gap-2 text-sm text-muted-foreground">
                <Clock size={14} /> Tugash: <span className="font-medium text-foreground">{formatDate(activeSub.end_date)}</span>
              </div>
              {activeSub.remaining_visits !== null && (
                <div className="flex items-center gap-2 text-sm text-muted-foreground">
                  <Zap size={14} /> Qolgan tashriflar: <span className="font-medium text-foreground">{activeSub.remaining_visits}</span>
                </div>
              )}
              <div className="flex items-center gap-2 text-sm text-muted-foreground">
                <Wallet size={14} /> To'langan: <span className="font-medium text-foreground">{formatPrice(activeSub.paid_amount)}</span>
              </div>
            </div>
          )}
        </div>

        {/* RIGHT: Tabs */}
        <div className="lg:col-span-2 space-y-4">

          {/* Tab bar */}
          <div className="flex items-center gap-1 bg-muted/50 rounded-xl p-1 border border-border">
            {([
              ['subscriptions', <CreditCard size={14} />, 'Obunalar'],
              ['payments', <Wallet size={14} />, "To'lovlar tarixi"],
              ['logs', <BookOpen size={14} />, 'Tarix'],
            ] as const).map(([tab, icon, label]) => (
              <button
                key={tab}
                onClick={() => setActiveTab(tab as any)}
                className={`flex items-center gap-2 flex-1 justify-center px-3 py-2 rounded-lg text-sm font-medium transition-all ${
                  activeTab === tab ? 'bg-card text-foreground shadow-sm' : 'text-muted-foreground hover:text-foreground'
                }`}
              >
                {icon} {label}
              </button>
            ))}
          </div>

          {/* SUBSCRIPTIONS TAB */}
          {activeTab === 'subscriptions' && (
            <div className="bg-card border border-border rounded-2xl shadow-sm overflow-hidden">
              <div className="p-4 sm:p-5 border-b border-border flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <CreditCard size={18} className="text-primary" />
                  <h2 className="font-bold">Obunalar</h2>
                  <span className="text-xs bg-primary/10 text-primary px-2 py-0.5 rounded-full">{subs.length}</span>
                </div>
                <button
                  onClick={() => { setSubForm({ tariff_id: '', start_date: todayTashkent(), payment_method: 'CASH' }); setEditSubId(null); setShowSubModal(true); }}
                  className="flex items-center gap-1.5 px-3 py-1.5 bg-primary text-primary-foreground rounded-lg text-sm font-medium hover:bg-primary/90 transition-colors shrink-0"
                >
                  <Plus size={14} /> Yangi obuna
                </button>
              </div>

              {subs.length === 0 ? (
                <div className="text-center py-12 text-muted-foreground flex flex-col items-center gap-2">
                  <CreditCard size={32} className="opacity-20" />
                  <p>Obunalar yo'q</p>
                </div>
              ) : (
                <div className="divide-y divide-border">
                  {subs.map(sub => {
                    const isActive = sub.is_active;
                    const isCurrent = isCurrentSub(sub);
                    const isQueued = isActive && sub.start_date > todayStr;
                    const activeFreezes = sub.freezes?.filter(f => f.status === 'ACTIVE') || [];
                    // A scheduled future freeze is ACTIVE in the DB but the
                    // member still has access today; only a freeze covering
                    // today makes the subscription frozen right now.
                    const isFrozen = activeFreezes.some(
                      f => f.start_date <= todayStr && f.end_date >= todayStr,
                    );
                    const subTariff = tariffs.find(t => t.id === sub.tariff_id);
                    const isLimited = sub.remaining_visits !== null;

                    return (
                      <div key={sub.id} className={`flex flex-col md:flex-row items-start md:items-center justify-between p-5 border border-border rounded-xl bg-card shadow-sm w-full gap-4 ${isCurrent || isQueued ? '' : 'opacity-60'}`}>
                        
                        {/* Column 1: Title & Admin */}
                        <div className="flex flex-col gap-1.5 min-w-[140px]">
                          <div className="flex items-center gap-2 font-semibold text-foreground flex-wrap">
                            <span className="text-sm">{sub.tariff_name || subTariff?.name || '-'}</span>
                            {isCurrent && !isFrozen && (
                              <span className="text-[10px] bg-green-500/15 text-green-600 px-2 py-0.5 rounded-full font-bold">FAOL</span>
                            )}
                            {isQueued && (
                              <span className="text-[10px] bg-amber-500/15 text-amber-600 px-2 py-0.5 rounded-full font-bold">NAVBATDA</span>
                            )}
                            {isFrozen && (
                              <span className="text-[10px] bg-blue-500/15 text-blue-600 px-2 py-0.5 rounded-full font-bold">MUZLATILGAN</span>
                            )}
                            {isActive && !isCurrent && !isQueued && (
                              <span className="text-[10px] bg-muted text-muted-foreground px-2 py-0.5 rounded-full font-bold">TUGAGAN</span>
                            )}
                            {!isActive && (
                              <span className="text-[10px] bg-muted text-muted-foreground px-2 py-0.5 rounded-full font-bold">ESKI</span>
                            )}
                          </div>
                          {sub.created_by_admin_name && (
                            <div className="flex items-center gap-1.5 text-xs text-muted-foreground">
                              <User size={12} /> Admin: {sub.created_by_admin_name}
                            </div>
                          )}
                        </div>

                        {/* Column 2: Dates */}
                        <div className="flex flex-col gap-1.5 text-sm text-muted-foreground">
                          <div className="flex items-center gap-2">
                            <Calendar size={14} /> {formatDate(sub.start_date)} - {formatDate(sub.end_date)}
                          </div>
                          <div className="flex items-center gap-2 text-xs text-muted-foreground/70">
                            <Clock size={13} /> Qo'shilgan: {formatDate(sub.created_at)}
                          </div>
                        </div>

                        {/* Column 3: Price & Remaining */}
                        <div className="flex flex-col gap-1.5 text-sm font-medium text-foreground">
                          <div className="flex items-center gap-2">
                            <Wallet size={14} className="text-muted-foreground" /> {formatPrice(sub.paid_amount)}
                          </div>
                          {isLimited && sub.remaining_visits !== null && (
                            <div className="flex items-center gap-2 text-xs text-blue-600">
                              <Zap size={13} /> Qolgan: {sub.remaining_visits} ta
                            </div>
                          )}
                        </div>

                        {/* Column 4: Actions */}
                        <div className="flex items-center gap-4 ml-auto">
                          {isActive && !isFrozen && (
                            <button
                              onClick={() => { setSelectedSub(sub.id); setShowFreezeModal(true); }}
                              className="text-muted-foreground hover:text-blue-600 transition-colors cursor-pointer" title="Muzlatish"
                            >
                              <Snowflake size={17} />
                            </button>
                          )}
                          {isActive && isLimited && (
                            <button
                              onClick={() => { setSelectedSub(sub.id); setShowVisitsModal(true); }}
                              className="text-muted-foreground hover:text-primary transition-colors cursor-pointer" title="Tashrif qo'shish"
                            >
                              <Plus size={17} />
                            </button>
                          )}
                          <button onClick={() => { setEditSubId(sub.id); setSubForm({ tariff_id: sub.tariff_id, start_date: sub.start_date, payment_method: sub.payment_method || 'CASH' }); setShowSubModal(true); }} className="text-muted-foreground hover:text-primary transition-colors cursor-pointer" title="Tahrirlash"><Edit size={17} /></button>
                            <button
                            onClick={() => setShowDeleteSubConfirm(sub.id)}
                            className="text-muted-foreground hover:text-destructive transition-colors cursor-pointer" title="O'chirish"
                          >
                            <Trash2 size={17} />
                          </button>
                        </div>

                        {/* Freeze rows — full width below */}
                        {sub.freezes?.length > 0 && (
                          <div className="w-full mt-1 space-y-1.5">
                            {sub.freezes.map(frz => (
                              <div key={frz.id} className="flex items-center justify-between bg-blue-500/10 rounded-lg px-3 py-1.5 text-xs">
                                <div className="flex items-center gap-2">
                                  <Snowflake size={12} className="text-blue-500" />
                                  <span>{formatDate(frz.start_date)} - {formatDate(frz.end_date)} ({frz.days_count} kun)</span>
                                </div>
                                {frz.status === 'ACTIVE' && (
                                  <button onClick={() => handleUnfreeze(frz.id)} className="text-blue-600 hover:underline font-medium flex items-center gap-1">
                                    <RotateCcw size={11} /> Eritish
                                  </button>
                                )}
                              </div>
                            ))}
                          </div>
                        )}
                      </div>
                    );
                  })}
                </div>
              )}
            </div>
          )}

          {/* PAYMENTS TAB */}
          {activeTab === 'payments' && (
            <div className="bg-card border border-border rounded-2xl shadow-sm overflow-hidden">
              <div className="p-5 border-b border-border flex items-center gap-2">
                <Wallet size={18} className="text-primary" />
                <h2 className="font-bold">To'lovlar tarixi</h2>
                <span className="text-xs bg-primary/10 text-primary px-2 py-0.5 rounded-full">{subs.length} ta to'lov</span>
              </div>

              {subs.length === 0 ? (
                <div className="text-center py-12 text-muted-foreground flex flex-col items-center gap-2">
                  <Wallet size={32} className="opacity-20" />
                  <p>To'lovlar tarixi yo'q</p>
                </div>
              ) : (
                <>
                  {/* Total */}
                  <div className="px-5 py-3 bg-muted/30 border-b border-border flex items-center justify-between text-sm">
                    <span className="text-muted-foreground">Jami to'langan:</span>
                    <span className="font-bold text-lg text-primary">
                      {formatPrice(subs.reduce((acc, s) => acc + Number(s.paid_amount || 0), 0))}
                    </span>
                  </div>
                  <div className="divide-y divide-border">
                    {subs.map((sub, idx) => {
                      const subTariff = tariffs.find(t => t.id === sub.tariff_id);
                      return (
                        <div key={sub.id} className="p-4 flex items-center justify-between hover:bg-muted/30 transition-colors">
                          <div className="flex items-center gap-3">
                            <div className={`w-9 h-9 rounded-full flex items-center justify-center text-xs font-bold ${isCurrentSub(sub) ? 'bg-green-500/15 text-green-600' : 'bg-muted text-muted-foreground'}`}>
                              {idx + 1}
                            </div>
                            <div>
                              <p className="font-medium text-sm">{sub.tariff_name || subTariff?.name || '—'}</p>
                              <div className="flex items-center gap-2 text-xs text-muted-foreground mt-0.5">
                                <span>{formatDate(sub.start_date)} — {formatDate(sub.end_date)}</span>
                                {sub.created_by_admin_name && (
                                  <>
                                    <span>•</span>
                                    <span>Qabul qildi: <span className="font-medium text-foreground">{sub.created_by_admin_name}</span></span>
                                  </>
                                )}
                              </div>
                              <p className="text-xs text-muted-foreground">{formatDate(sub.created_at)}</p>
                            </div>
                          </div>
                          <div className="text-right">
                            <p className="font-bold text-primary">{formatPrice(sub.paid_amount)}</p>
                            {isCurrentSub(sub)
                              ? <span className="text-xs text-green-600 flex items-center gap-1 justify-end"><CheckCircle2 size={11} />Faol</span>
                              : sub.is_active && sub.start_date > todayStr
                              ? <span className="text-xs text-amber-600 flex items-center gap-1 justify-end"><Clock size={11} />Navbatda</span>
                              : <span className="text-xs text-muted-foreground flex items-center gap-1 justify-end"><XCircle size={11} />Eski</span>
                            }
                          </div>
                        </div>
                      );
                    })}
                  </div>
                </>
              )}
            </div>
          )}

          {/* HISTORY TAB */}
          {activeTab === 'logs' && (
            <HistoryTabSection logs={logs} />
          )}
        </div>
      </div>

      {/* === MODALS === */}

      {/* Edit member */}
      {showEditModal && (
        <Portal>
          <div className="fixed inset-0 bg-black/60 backdrop-blur-sm flex items-center justify-center p-4 z-50">
            <div className="bg-card w-full max-w-md rounded-2xl shadow-xl overflow-hidden animate-in fade-in zoom-in duration-200">
              <div className="p-6 border-b border-border"><h3 className="text-lg font-bold">Tahrirlash</h3></div>
              <form onSubmit={handleEditMember} className="p-6 space-y-4 max-h-[75vh] overflow-y-auto">
                
                {/* Photo Update Section */}
                <div className="space-y-2">
                  <label className="text-sm font-medium">Yangi rasm (ixtiyoriy)</label>
                  <div className="grid grid-cols-2 gap-2 mb-2">
                    {([['upload', Upload, 'Yuklash'], ['webcam', Camera, 'Kamera']] as const).map(([mode, Icon, label]) => (
                      <button key={mode} type="button"
                        onClick={() => setEditUseWebcam(mode === 'webcam')}
                        className={`flex items-center justify-center gap-2 py-2 rounded-xl border text-sm font-medium transition-colors ${(mode === 'webcam') === editUseWebcam ? 'border-primary bg-primary/10 text-primary' : 'border-border text-muted-foreground hover:bg-accent'}`}>
                        <Icon size={15} /> {label}
                      </button>
                    ))}
                  </div>
                  {editPreview ? (
                    <div className="relative w-28 h-28 rounded-xl overflow-hidden border border-border mx-auto">
                      <img src={editPreview} alt="Preview" className="w-full h-full object-cover" />
                      <button type="button" onClick={() => { setEditPreview(null); setEditPhotoFile(null); }}
                        className="absolute top-1 right-1 w-6 h-6 rounded-full bg-black/60 flex items-center justify-center text-white">
                        <X size={11} />
                      </button>
                    </div>
                  ) : !editUseWebcam ? (
                    <label className={`flex flex-col items-center gap-2 p-4 border-2 border-dashed rounded-xl cursor-pointer hover:border-primary/50 transition-colors border-border`}>
                      <Upload size={20} className="text-muted-foreground" />
                      <p className="text-xs font-medium text-center">Yangi rasm tanlash (tanlasangiz turniketga yangilanadi)</p>
                      <input type="file" accept="image/*" className="hidden" onChange={e => { if (e.target.files?.[0]) handleEditFile(e.target.files[0]); }} />
                    </label>
                  ) : (
                    <div className="rounded-xl overflow-hidden border border-border">
                       <WebcamCapture onCapture={f => { handleEditFile(f); setEditUseWebcam(false); }} />
                    </div>
                  )}
                </div>

                <div className="space-y-2">
                  <label className="text-sm font-medium">Ism</label>
                  <input type="text" required value={editForm.full_name} onChange={e => setEditForm({ ...editForm, full_name: e.target.value })} className="w-full bg-background border border-input rounded-xl px-4 py-2.5 outline-none focus:ring-2 focus:ring-primary/50" />
                </div>
                <div className="space-y-2">
                  <label className="text-sm font-medium">Telefon</label>
                  <input type="text" required value={editForm.phone} onChange={e => setEditForm({ ...editForm, phone: e.target.value })} className="w-full bg-background border border-input rounded-xl px-4 py-2.5 outline-none focus:ring-2 focus:ring-primary/50" />
                </div>
                <div className="flex justify-end gap-3 mt-6">
                  <button type="button" onClick={() => setShowEditModal(false)} className="px-5 py-2.5 rounded-xl hover:bg-muted font-medium transition-colors">Bekor</button>
                  <button type="submit" disabled={submitting} className="px-5 py-2.5 bg-primary text-primary-foreground rounded-xl font-medium flex items-center justify-center min-w-[100px] hover:bg-primary/90 transition-colors">
                    {submitting ? <Loader2 size={18} className="animate-spin" /> : 'Saqlash'}
                  </button>
                </div>
              </form>
            </div>
          </div>
        </Portal>
      )}

      {/* Add subscription */}
      {showSubModal && (
        <Portal>
          <div className="fixed inset-0 bg-black/60 backdrop-blur-sm flex items-center justify-center p-4 z-50">
            <div className="bg-card w-full max-w-md rounded-2xl shadow-xl overflow-hidden animate-in fade-in zoom-in duration-200">
              <div className="p-6 border-b border-border"><h3 className="text-lg font-bold">Yangi obuna qo'shish</h3></div>
              <form onSubmit={handleAddSub} className="p-6 space-y-4">
                <div className="space-y-2">
                  <label className="text-sm font-medium">Tarif</label>
                  <select required value={subForm.tariff_id} onChange={e => setSubForm({ ...subForm, tariff_id: e.target.value })} className="w-full bg-background border border-input rounded-xl px-4 py-2.5 outline-none focus:ring-2 focus:ring-primary/50">
                    <option value="">Tanlang...</option>
                    {tariffs.filter(t => t.is_active).map(tItem => (
                      <option key={tItem.id} value={tItem.id}>
                        {tItem.name} — {formatPrice(tItem.price)}
                      </option>
                    ))}
                  </select>
                </div>
                <div className="space-y-2">
                  <label className="text-sm font-medium">Boshlanish sanasi</label>
                  <input type="date" required value={subForm.start_date} onChange={e => setSubForm({ ...subForm, start_date: e.target.value })} className="w-full bg-background border border-input rounded-xl px-4 py-2.5 outline-none focus:ring-2 focus:ring-primary/50" />
                </div>
                <div className="space-y-2">
                  <label className="text-sm font-medium">To'lov turi</label>
                  <select
                    value={subForm.payment_method || 'CASH'}
                    onChange={e => setSubForm({ ...subForm, payment_method: e.target.value })}
                    className="w-full bg-background border border-input rounded-xl px-4 py-2.5 outline-none focus:ring-2 focus:ring-primary/50 text-sm"
                  >
                    <option value="CASH">💵 Naqd pul</option>
                    <option value="CARD">💳 Plastik karta</option>
                    <option value="CLICK">📱 Click</option>
                    <option value="PAYME">📱 Payme</option>
                    <option value="OTHER">🔹 Boshqa</option>
                  </select>
                </div>
                {subForm.tariff_id && (
                  <div className="bg-muted/50 rounded-xl p-3 text-sm">
                    {(() => {
                      const t = tariffs.find(t => t.id === subForm.tariff_id);
                      if (!t) return null;
                      return (
                        <div className="space-y-1 text-muted-foreground">
                          <div>Muddat: <span className="font-medium text-foreground">{t.duration_days} kun</span></div>
                          <div>Narx: <span className="font-bold text-primary">{formatPrice(t.price)}</span></div>
                          {t.type === 'LIMITED_VISITS' && <div>Tashriflar: <span className="font-medium text-foreground">{t.visit_limit} ta</span></div>}
                        </div>
                      );
                    })()}
                  </div>
                )}
                <div className="flex justify-end gap-3 mt-6">
                  <button type="button" onClick={() => { setShowSubModal(false); setEditSubId(null); }} className="px-5 py-2.5 rounded-xl hover:bg-muted font-medium transition-colors">Bekor</button>
                  <button type="submit" disabled={submitting} className="px-5 py-2.5 bg-primary text-primary-foreground rounded-xl font-medium flex items-center justify-center min-w-[100px] hover:bg-primary/90 transition-colors">
                    {submitting ? <Loader2 size={18} className="animate-spin" /> : (editSubId ? "Saqlash" : "Qo'shish")}
                  </button>
                </div>
              </form>
            </div>
          </div>
        </Portal>
      )}

      {/* Delete sub confirm */}
      {showDeleteSubConfirm && (
        <Portal>
          <div className="fixed inset-0 bg-black/60 backdrop-blur-sm flex items-center justify-center p-4 z-50">
            <div className="bg-card w-full max-w-sm rounded-2xl shadow-xl overflow-hidden animate-in fade-in zoom-in duration-200">
              <div className="p-6 space-y-4">
                <div className="w-12 h-12 rounded-full bg-destructive/10 flex items-center justify-center mx-auto">
                  <AlertCircle size={24} className="text-destructive" />
                </div>
                <div className="text-center">
                  <h3 className="text-lg font-bold">Obunani o'chirish</h3>
                  <p className="text-sm text-muted-foreground mt-1">Ushbu obunani o'chirishni tasdiqlaysizmi? Bu amalni qaytarib bo'lmaydi.</p>
                </div>
                <div className="flex justify-center gap-3">
                  <button onClick={() => setShowDeleteSubConfirm(null)} className="px-5 py-2.5 rounded-xl hover:bg-muted font-medium transition-colors">Bekor</button>
                  <button onClick={() => handleDeleteSub(showDeleteSubConfirm)} disabled={submitting} className="px-5 py-2.5 bg-destructive text-destructive-foreground rounded-xl font-medium flex items-center justify-center min-w-[100px] hover:bg-destructive/90 transition-colors">
                    {submitting ? <Loader2 size={18} className="animate-spin" /> : "O'chirish"}
                  </button>
                </div>
              </div>
            </div>
          </div>
        </Portal>
      )}

      {/* Freeze */}
      {showFreezeModal && (
        <Portal>
          <div className="fixed inset-0 bg-black/60 backdrop-blur-sm flex items-center justify-center p-4 z-50">
            <div className="bg-card w-full max-w-md rounded-2xl shadow-xl overflow-hidden animate-in fade-in zoom-in duration-200">
              <div className="p-6 border-b border-border"><h3 className="text-lg font-bold">Muzlatish</h3></div>
              <form onSubmit={handleFreeze} className="p-6 space-y-4">
                <div className="space-y-2">
                  <label className="text-sm font-medium">Boshlanish</label>
                  <input type="date" required value={freezeForm.start_date} onChange={e => setFreezeForm({ ...freezeForm, start_date: e.target.value })} className="w-full bg-background border border-input rounded-xl px-4 py-2.5 outline-none focus:ring-2 focus:ring-primary/50" />
                </div>
                <div className="space-y-2">
                  <label className="text-sm font-medium">Tugash</label>
                  <input type="date" required value={freezeForm.end_date} onChange={e => setFreezeForm({ ...freezeForm, end_date: e.target.value })} className="w-full bg-background border border-input rounded-xl px-4 py-2.5 outline-none focus:ring-2 focus:ring-primary/50" />
                </div>
                <div className="flex justify-end gap-3 mt-6">
                  <button type="button" onClick={() => setShowFreezeModal(false)} className="px-5 py-2.5 rounded-xl hover:bg-muted font-medium transition-colors">Bekor</button>
                  <button type="submit" disabled={submitting} className="px-5 py-2.5 bg-blue-600 text-white rounded-xl font-medium flex items-center gap-2 hover:bg-blue-700 transition-colors">
                    {submitting ? <Loader2 size={18} className="animate-spin" /> : <><Snowflake size={15} /> Muzlatish</>}
                  </button>
                </div>
              </form>
            </div>
          </div>
        </Portal>
      )}

      {/* Add visits */}
      {showVisitsModal && (
        <Portal>
          <div className="fixed inset-0 bg-black/60 backdrop-blur-sm flex items-center justify-center p-4 z-50">
            <div className="bg-card w-full max-w-md rounded-2xl shadow-xl overflow-hidden animate-in fade-in zoom-in duration-200">
              <div className="p-6 border-b border-border"><h3 className="text-lg font-bold">Tashrif qo'shish</h3></div>
              <form onSubmit={handleAddVisits} className="p-6 space-y-4">
                <div className="space-y-2">
                  <label className="text-sm font-medium">Tashriflar soni</label>
                  <input type="number" min={1} max={100} required value={visitsForm.visits} onChange={e => setVisitsForm({ ...visitsForm, visits: Number(e.target.value) })} className="w-full bg-background border border-input rounded-xl px-4 py-2.5 outline-none focus:ring-2 focus:ring-primary/50" />
                </div>
                <div className="space-y-2">
                  <label className="text-sm font-medium">Izoh (ixtiyoriy)</label>
                  <input type="text" value={visitsForm.note} onChange={e => setVisitsForm({ ...visitsForm, note: e.target.value })} placeholder="..." className="w-full bg-background border border-input rounded-xl px-4 py-2.5 outline-none focus:ring-2 focus:ring-primary/50" />
                </div>
                <div className="flex justify-end gap-3 mt-6">
                  <button type="button" onClick={() => setShowVisitsModal(false)} className="px-5 py-2.5 rounded-xl hover:bg-muted font-medium transition-colors">Bekor</button>
                  <button type="submit" disabled={submitting} className="px-5 py-2.5 bg-primary text-primary-foreground rounded-xl font-medium flex items-center gap-2 hover:bg-primary/90 transition-colors">
                    {submitting ? <Loader2 size={18} className="animate-spin" /> : <><Plus size={15} /> Qo'shish</>}
                  </button>
                </div>
              </form>
            </div>
          </div>
        </Portal>
      )}
    </div>
  );
}



