'use client';
import { useEffect, useState, useCallback, useMemo } from 'react';
import Link from 'next/link';
import { api } from '@/lib/api';
import { useLanguage } from '@/lib/i18n';
import { AccessLog } from '@/lib/types';
import { 
  BookOpen, Search, LogIn, LogOut, ShieldCheck, ShieldAlert, 
  CreditCard, Trash2, Snowflake, RotateCcw, Plus, User, Edit,
  Loader2, Calendar as CalendarIcon, Download, XCircle, Image as ImageIcon, Tag,
  CalendarDays,
} from 'lucide-react';
import { API_BASE_URL } from '@/lib/api';
import { Portal } from '@/components/portal';

const EVENT_CONFIG: Record<string, { label: string; icon: React.ReactNode; color: string; bg: string; category: string }> = {
  FACE_VERIFIED:         { label: 'Yuz orqali kirdi',           icon: <LogIn size={16} />,       color: 'text-green-600',   bg: 'bg-green-100',   category: 'kirish' },
  MANUAL_BUTTON:         { label: "Qo'lda ochildi",             icon: <ShieldCheck size={16} />, color: 'text-amber-600',   bg: 'bg-amber-100',   category: 'kirish' },
  DENIED_EXPIRED:        { label: 'Kirish rad - muddat tugagan', icon: <ShieldAlert size={16} />, color: 'text-red-600',     bg: 'bg-red-100',     category: 'kirish' },
  DENIED_UNKNOWN:        { label: "Kirish rad - noma'lum",      icon: <ShieldAlert size={16} />, color: 'text-red-600',     bg: 'bg-red-100',     category: 'kirish' },
  SUBSCRIPTION_CREATED:  { label: "Obuna qo'shildi",            icon: <CreditCard size={16} />,  color: 'text-blue-600',    bg: 'bg-blue-100',    category: 'obuna' },
  SUBSCRIPTION_DELETED:  { label: "Obuna o'chirildi",           icon: <Trash2 size={16} />,      color: 'text-red-600',     bg: 'bg-red-100',     category: 'obuna' },
  SUBSCRIPTION_UPDATED:  { label: "Obuna tahrirlandi",        icon: <Edit size={16} />,        color: 'text-orange-600',  bg: 'bg-orange-100',  category: 'obuna' },
  SUBSCRIPTION_FROZEN:   { label: 'Obuna muzlatildi',           icon: <Snowflake size={16} />,   color: 'text-sky-600',     bg: 'bg-sky-100',     category: 'obuna' },
  SUBSCRIPTION_UNFROZEN: { label: 'Muzlatish bekor',            icon: <RotateCcw size={16} />,   color: 'text-teal-600',    bg: 'bg-teal-100',    category: 'obuna' },
  MANUAL_VISIT_ADD:      { label: "Tashrif qo'lda qo'shildi",   icon: <Plus size={16} />,        color: 'text-indigo-600',  bg: 'bg-indigo-100',  category: 'admin' },
  MEMBER_CREATED:        { label: "Mijoz qo'shildi",            icon: <User size={16} />,        color: 'text-emerald-600', bg: 'bg-emerald-100', category: 'admin' },
  MEMBER_UPDATED:        { label: "Ma'lumot tahrirlandi",       icon: <Edit size={16} />,        color: 'text-orange-600',  bg: 'bg-orange-100',  category: 'admin' },
  MEMBER_DELETED:        { label: "Mijoz o'chirildi",           icon: <Trash2 size={16} />,      color: 'text-red-600',     bg: 'bg-red-100',     category: 'admin' },
  TARIFF_CREATED:        { label: "Yangi tarif qo'shildi",      icon: <Tag size={16} />,         color: 'text-blue-600',    bg: 'bg-blue-100',    category: 'admin' },
  TARIFF_UPDATED:        { label: "Tarif tahrirlandi",          icon: <Edit size={16} />,        color: 'text-orange-600',  bg: 'bg-orange-100',  category: 'admin' },
  MEMBER_BLOCKED:        { label: "Mijoz bloklandi",            icon: <ShieldAlert size={16} />, color: 'text-red-600',     bg: 'bg-red-100',     category: 'admin' },
  MEMBER_UNBLOCKED:      { label: "Blok olib tashlandi",         icon: <ShieldCheck size={16} />, color: 'text-green-600',   bg: 'bg-green-100',   category: 'admin' },
  TARIFF_DELETED:        { label: "Tarif o'chirildi",           icon: <Trash2 size={16} />,      color: 'text-red-600',     bg: 'bg-red-100',     category: 'admin' },
  AUTO_CHECKOUT:         { label: 'Avtomatik chiqarildi',       icon: <LogOut size={16} />,      color: 'text-blue-600',    bg: 'bg-blue-100',    category: 'kirish' },
  MANUAL_CHECKOUT:       { label: "Qo'lda chiqarildi",          icon: <LogOut size={16} />,      color: 'text-blue-600',    bg: 'bg-blue-100',    category: 'kirish' },
};

const CATEGORIES = [
  { key: 'all',    label: 'Barchasi' },
  { key: 'kirish', label: 'Kirish / Chiqish' },
  { key: 'obuna',  label: 'Obunalar' },
  { key: 'admin',  label: 'Admin amallari' },
];

export default function GlobalHistoryPage() {
  const { t } = useLanguage();
  const [logs, setLogs] = useState<AccessLog[]>([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');
  const [cat, setCat] = useState('all');
  const [dateFrom, setDateFrom] = useState('');
  const [dateTo, setDateTo] = useState('');
  const [zoomUrl, setZoomUrl] = useState<string | null>(null);
  const [visibleCount, setVisibleCount] = useState(100);

  const fetchLogs = useCallback(async () => {
    setLoading(true);
    try {
      let url = '/logs?limit=2000';
      if (dateFrom) url += `&date_from=${dateFrom}T00:00:00`;
      if (dateTo) url += `&date_to=${dateTo}T23:59:59.999999`;
      
      const res = await api.get<AccessLog[]>(url);
      setLogs(Array.isArray(res.data) ? res.data : []);
    } catch (e) {
      console.error(e);
    } finally {
      setLoading(false);
    }
  }, [dateFrom, dateTo]);

  useEffect(() => { fetchLogs(); }, [fetchLogs]);

  // Reset visible count when filters change
  useEffect(() => { setVisibleCount(100); }, [search, cat, dateFrom, dateTo]);

  const getCfg = (et: string, direction?: string) => {
    // Exits also use FACE_VERIFIED, so the label must follow the direction.
    if (et === 'FACE_VERIFIED' && direction === 'OUT') {
      return {
        label: 'Yuz orqali chiqdi',
        icon: <LogOut size={16} />,
        color: 'text-blue-600',
        bg: 'bg-blue-100',
        category: 'kirish',
      };
    }
    return EVENT_CONFIG[et] ?? {
      label: et, icon: <BookOpen size={16} />, color: 'text-gray-600', bg: 'bg-gray-100', category: 'other',
    };
  };

  const filteredLogs = useMemo(() => {
    return logs.filter(log => {
      const cfg = getCfg(log.event_type, log.direction);
      if (cat !== 'all' && cfg.category !== cat) return false;
      if (search) {
        const q = search.toLowerCase();
        return (
          log.event_type.toLowerCase().includes(q) ||
          cfg.label.toLowerCase().includes(q) ||
          (log.note?.toLowerCase().includes(q) ?? false) ||
          (log.admin_name?.toLowerCase().includes(q) ?? false) ||
          (log.member_name?.toLowerCase().includes(q) ?? false)
        );
      }
      return true;
    });
  }, [logs, cat, search]);



  const exportExcel = async () => {
    let url = '/logs/export/excel?';
    if (dateFrom) url += '&date_from=' + dateFrom + 'T00:00:00';
    if (dateTo) url += '&date_to=' + dateTo + 'T23:59:59.999999';
    const res = await api.get(url, { responseType: 'blob' });
    const blobUrl = URL.createObjectURL(res.data);
    const a = document.createElement('a');
    a.href = blobUrl; a.download = 'tarix_hisoboti.xlsx'; a.click();
    URL.revokeObjectURL(blobUrl);
  };

  return (
    <div className="space-y-6 max-w-7xl mx-auto pb-12 animate-in fade-in duration-300">

      {/* TABS */}
      <div className="flex items-center gap-1 p-1 bg-muted rounded-xl w-fit">
        <Link href="/history" className="flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium text-muted-foreground hover:text-foreground transition-colors">
          <CalendarDays size={15} /> Oylik tarix
        </Link>
        <span className="flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium bg-card text-foreground shadow-sm">
          <BookOpen size={15} /> Jurnal
        </span>
      </div>
      
      {/* HEADER */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-foreground">Tarix va Jurnallar</h1>
          <p className="text-muted-foreground text-sm mt-1">Tizimdagi barcha harakatlar ro'yxati</p>
        </div>
        <div className="flex items-center gap-3">
          <button onClick={exportExcel} className="flex items-center gap-2 px-4 py-2 rounded-lg bg-background border border-border text-sm font-medium hover:bg-muted transition-colors">
            <Download size={16} /> Excel yuklash
          </button>
          <button onClick={fetchLogs} className="flex items-center gap-2 px-4 py-2 rounded-lg bg-primary text-primary-foreground text-sm font-medium hover:bg-primary/90 transition-colors">
            <RotateCcw size={16} className={loading ? "animate-spin" : ""} /> Yangilash
          </button>
        </div>
      </div>



      {/* FILTERS CARD */}
      <div className="bg-card border border-border rounded-xl p-4 space-y-4">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
          
          <div className="flex items-center gap-2 overflow-x-auto hide-scrollbar">
            {CATEGORIES.map(c => (
              <button key={c.key} onClick={() => setCat(c.key)}
                className={`shrink-0 text-sm px-4 py-1.5 rounded-lg font-medium transition-colors border ${
                  cat === c.key 
                  ? 'bg-foreground text-background border-foreground' 
                  : 'bg-background text-muted-foreground border-border hover:bg-muted'
                }`}>
                {c.label}
              </button>
            ))}
          </div>

          <div className="flex flex-col sm:flex-row items-center gap-3 w-full md:w-auto">
            <div className="flex items-center gap-2 bg-background border border-border rounded-lg px-3 py-1.5 w-full sm:w-auto focus-within:border-primary transition-colors">
              <CalendarIcon size={14} className="text-muted-foreground" />
              <input type="date" value={dateFrom} onChange={e => setDateFrom(e.target.value)} className="bg-transparent outline-none text-sm w-full" />
            </div>
            <span className="text-muted-foreground hidden sm:block">-</span>
            <div className="flex items-center gap-2 bg-background border border-border rounded-lg px-3 py-1.5 w-full sm:w-auto focus-within:border-primary transition-colors">
              <CalendarIcon size={14} className="text-muted-foreground" />
              <input type="date" value={dateTo} onChange={e => setDateTo(e.target.value)} className="bg-transparent outline-none text-sm w-full" />
            </div>
            <div className="flex items-center gap-2 bg-background border border-border rounded-lg px-3 py-1.5 w-full sm:w-64 focus-within:border-primary transition-colors">
              <Search size={16} className="text-muted-foreground" />
              <input type="text" placeholder="Qidirish (ism, izoh, admin)..." value={search} onChange={e => setSearch(e.target.value)} className="bg-transparent outline-none w-full text-sm" />
            </div>
          </div>
        </div>
      </div>

      {/* TABLE VIEW */}
      <div className="bg-card border border-border rounded-xl overflow-hidden">
        {loading ? (
          <div className="py-24 flex flex-col items-center gap-3 text-muted-foreground">
            <Loader2 size={32} className="animate-spin text-primary" />
            <p className="text-sm">Yuklanmoqda...</p>
          </div>
        ) : filteredLogs.length === 0 ? (
          <div className="py-24 flex flex-col items-center gap-3 text-muted-foreground">
            <Search size={40} className="opacity-20" />
            <p className="font-medium text-foreground">Hech narsa topilmadi</p>
            <p className="text-sm">Tanlangan filtrlar bo'yicha ma'lumot yo'q.</p>
          </div>
        ) : (
            <>
              <div className="overflow-x-auto">
            <table className="w-full text-sm text-left">
              <thead className="text-xs text-muted-foreground bg-muted/50 uppercase border-b border-border">
                <tr>
                  <th className="px-4 py-3 font-medium">Sana va Vaqt</th>
                  <th className="px-4 py-3 font-medium">Hodisa turkum</th>
                  <th className="px-4 py-3 font-medium">Mijoz</th>
                  <th className="px-4 py-3 font-medium">Admin / Tizim</th>
                  <th className="px-4 py-3 font-medium">Izoh</th>
                  <th className="px-4 py-3 font-medium text-right">Rasm</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {filteredLogs.slice(0, visibleCount).map((log) => {
                  const cfg = getCfg(log.event_type, log.direction);
                  const dt = new Date(log.timestamp);
                  const dtTashkent = (s: Intl.DateTimeFormatOptions) =>
                    dt.toLocaleString('uz-UZ', { timeZone: 'Asia/Tashkent', ...s });
                  
                  return (
                    <tr key={log.id} className="hover:bg-muted/30 transition-colors">
                      {/* DATE */}
                      <td className="px-4 py-3 whitespace-nowrap">
                        <div className="font-medium text-foreground">{dtTashkent({ day: '2-digit', month: '2-digit', year: 'numeric' })}</div>
                        <div className="text-xs text-muted-foreground">{dtTashkent({ hour: '2-digit', minute: '2-digit' })}</div>
                      </td>
                      
                      {/* EVENT TYPE */}
                      <td className="px-4 py-3">
                        <div className="flex items-center gap-2">
                          <div className={`w-7 h-7 rounded flex items-center justify-center shrink-0 ${cfg.bg} ${cfg.color} dark:bg-card dark:border dark:border-border`}>
                            {cfg.icon}
                          </div>
                          <span className="font-medium">{cfg.label}</span>
                        </div>
                      </td>

                      {/* MEMBER */}
                      <td className="px-4 py-3 font-medium text-foreground">
                        {log.member_name || <span className="text-muted-foreground italic">-</span>}
                      </td>

                      {/* ADMIN */}
                      <td className="px-4 py-3 text-muted-foreground">
                        {log.admin_name || <span className="italic">Tizim</span>}
                      </td>

                      {/* NOTE */}
                      <td className="px-4 py-3">
                        {log.note ? (
                          <span className="bg-secondary px-2 py-1 rounded text-xs text-foreground/80 break-words max-w-xs inline-block">
                            {log.note}
                          </span>
                        ) : (
                          <span className="text-muted-foreground">-</span>
                        )}
                      </td>

                      {/* PHOTO */}
                      <td className="px-4 py-3 text-right">
                        {log.snapshot_url ? (
                          <button 
                            onClick={() => setZoomUrl(`${API_BASE_URL}${log.snapshot_url}`)}
                            className="inline-flex items-center justify-center w-10 h-10 rounded border border-border hover:border-primary/50 overflow-hidden transition-colors"
                            title="Rasmni ko'rish"
                          >
                            <img src={`${API_BASE_URL}${log.snapshot_url}`} alt="Face" className="w-full h-full object-cover" />
                          </button>
                        ) : (
                          <div className="inline-flex items-center justify-center w-10 h-10 rounded border border-dashed border-border/50 text-muted-foreground bg-muted/20">
                            <ImageIcon size={14} className="opacity-40" />
                          </div>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          {visibleCount < filteredLogs.length && (
            <div className="p-4 border-t border-border flex justify-center">
              <button onClick={() => setVisibleCount(v => v + 100)} className="px-6 py-2 bg-muted hover:bg-muted/80 text-foreground rounded-lg text-sm font-medium transition-colors">Yana yuklash (Ko'proq ko'rsatish)</button>
            </div>
          )}
          </>
        )}
      </div>

      {/* ZOOM MODAL */}
      {zoomUrl && (
        <Portal>
          <div className="fixed inset-0 z-[100] flex items-center justify-center p-4 bg-black/80" onClick={() => setZoomUrl(null)}>
            <div className="relative max-w-2xl w-full animate-in zoom-in-95 duration-200" onClick={e => e.stopPropagation()}>
              <img src={zoomUrl} alt="Zoomed snapshot" className="w-full rounded-xl border border-white/10 shadow-2xl" />
              <button onClick={() => setZoomUrl(null)} className="absolute -top-4 -right-4 w-10 h-10 rounded-full bg-destructive flex items-center justify-center text-white hover:bg-destructive/90 shadow-lg">
                <XCircle size={24} />
              </button>
            </div>
          </div>
        </Portal>
      )}
    </div>
  );
}
















