'use client';
import { useEffect, useState, useCallback } from 'react';
import { api } from '@/lib/api';
import { useLanguage, localizeApiError, type DictionaryKey } from '@/lib/i18n';
import { Tariff } from '@/lib/types';
import {
  Plus, Pencil, Loader2, Tag, X, Clock,
  Hash, ToggleLeft, ToggleRight, CheckCircle,
  Infinity, Zap, Wallet,
} from 'lucide-react';
import { formatDate, formatNumber } from '@/lib/utils';
import { Portal } from '@/components/portal';
/* ══════════════════════════════════════════════
   TARIFF MODAL
══════════════════════════════════════════════ */
function TariffModal({
  editTariff, onClose, onSaved }: { editTariff: Tariff | null; onClose: () => void; onSaved: () => void }) {
  const { t, lang } = useLanguage();
  const [form, setForm] = useState({
    name:          editTariff?.name          ?? '',
    type:          editTariff?.type          ?? 'UNLIMITED_DAYS',
    duration_days: editTariff?.duration_days ?? 30,
    visit_limit:   String(editTariff?.visit_limit ?? ''),
    price:         editTariff?.price         ?? '',
  });
  const [submitting, setSubmitting] = useState(false);
  const [error,      setError]      = useState('');

  const PRESETS: { labelKey: DictionaryKey; days: number }[] = [
    { labelKey: 'tariff.preset7',   days: 7 },
    { labelKey: 'tariff.preset14',  days: 14 },
    { labelKey: 'tariff.preset30',  days: 30 },
    { labelKey: 'tariff.preset60',  days: 60 },
    { labelKey: 'tariff.preset90',  days: 90 },
    { labelKey: 'tariff.preset180', days: 180 },
    { labelKey: 'tariff.preset365', days: 365 },
  ];

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true); setError('');
    try {
      const payload = {
        name: form.name, type: form.type,
        duration_days: Number(form.duration_days),
        visit_limit: form.type === 'LIMITED_VISITS' && form.visit_limit ? Number(form.visit_limit) : null,
        price: form.price,
      };
      if (editTariff) { await api.patch(`/tariffs/${editTariff.id}`, payload); }
      else            { await api.post('/tariffs', payload); }
      onSaved(); onClose();
    } catch (err: unknown) {
      const e = err as { response?: { data?: { detail?: string } } };
      setError(localizeApiError(e.response?.data?.detail, lang, t('tariff.saveFailed')));
    } finally { setSubmitting(false); }
  };

  const priceNum = parseFloat(form.price) || 0;
  const perDay   = priceNum && form.duration_days ? Math.round(priceNum / form.duration_days) : null;

  return (
    <Portal>
    <div className="fixed inset-0 z-[9999] flex items-center justify-center p-4 bg-black/70 backdrop-blur-sm">
      <div
        className="bg-card border border-border rounded-2xl w-full max-w-md shadow-2xl flex flex-col overflow-hidden"
        style={{ maxHeight: 'calc(100vh - 2rem)' }}
      >
        {/* Header */}
        <div className="flex items-center justify-between px-6 py-4 border-b border-border shrink-0">
          <div className="flex items-center gap-2">
            <Tag size={17} className="text-primary" />
            <h2 className="font-bold">{editTariff ? t('tariff.edit') : t('tariff.new')}</h2>
          </div>
          <button onClick={onClose} className="p-1.5 rounded-lg hover:bg-accent transition-colors text-muted-foreground">
            <X size={17} />
          </button>
        </div>

        {/* Scrollable body */}
        <form onSubmit={handleSubmit} id="tariff-form" className="flex-1 overflow-y-auto px-6 py-5 space-y-5 min-h-0">

          {/* Name */}
          <div className="space-y-1.5">
            <label className="text-sm font-medium">{t('tariff.name')} <span className="text-destructive">*</span></label>
            <input required value={form.name} onChange={e => setForm(f => ({ ...f, name: e.target.value }))}
              placeholder={t('tariff.namePlaceholder')}
              className="w-full px-3.5 py-2.5 rounded-lg bg-background border border-input text-sm focus:outline-none focus:ring-2 focus:ring-ring" />
          </div>

          {/* Type — only on create */}
          {!editTariff && (
            <div className="space-y-2">
              <label className="text-sm font-medium">{t('tariff.type')} <span className="text-destructive">*</span></label>
              <div className="grid grid-cols-2 gap-2">
                {[
                  { val: 'UNLIMITED_DAYS', label: t('tariff.timeBased'),  sub: t('tariff.timeDesc'), icon: Clock },
                  { val: 'LIMITED_VISITS', label: t('tariff.visitBased'), sub: t('tariff.visitDesc'), icon: Hash },
                ].map(({ val, label, sub, icon: Icon }) => (
                  <button key={val} type="button" onClick={() => setForm(f => ({ ...f, type: val as "UNLIMITED_DAYS" | "LIMITED_VISITS" }))}
                    className={`flex flex-col gap-1.5 p-3.5 rounded-xl border text-left transition-colors ${form.type === val ? 'border-primary bg-primary/5' : 'border-border hover:bg-accent/50'}`}>
                    <div className="flex items-center gap-2">
                      <Icon size={14} className={form.type === val ? 'text-primary' : 'text-muted-foreground'} />
                      <span className={`text-sm font-semibold ${form.type === val ? 'text-primary' : ''}`}>{label}</span>
                    </div>
                    <p className="text-xs text-muted-foreground">{sub}</p>
                  </button>
                ))}
              </div>
            </div>
          )}

          {/* Duration */}
          <div className="space-y-2">
            <label className="text-sm font-medium">{t('tariff.duration')} <span className="text-destructive">*</span></label>
            <div className="flex flex-wrap gap-1.5">
              {PRESETS.map(p => (
                <button key={p.days} type="button" onClick={() => setForm(f => ({ ...f, duration_days: p.days }))}
                  className={`px-2.5 py-1 rounded-lg text-xs font-medium border transition-colors ${form.duration_days === p.days ? 'border-primary bg-primary/10 text-primary' : 'border-border text-muted-foreground hover:bg-accent'}`}>
                  {t(p.labelKey)}
                </button>
              ))}
            </div>
            <input type="number" min={1} required value={form.duration_days}
              onChange={e => setForm(f => ({ ...f, duration_days: Number(e.target.value) }))}
              className="w-full px-3.5 py-2.5 rounded-lg bg-background border border-input text-sm focus:outline-none focus:ring-2 focus:ring-ring" />
          </div>

          {/* Visit limit */}
          {(form.type === 'LIMITED_VISITS' || editTariff?.type === 'LIMITED_VISITS') && (
            <div className="space-y-1.5">
              <label className="text-sm font-medium">{t('tariff.limit')}</label>
              <input type="number" min={1} value={form.visit_limit}
                onChange={e => setForm(f => ({ ...f, visit_limit: e.target.value }))}
                placeholder={t('tariff.egLimit')}
                className="w-full px-3.5 py-2.5 rounded-lg bg-background border border-input text-sm focus:outline-none focus:ring-2 focus:ring-ring" />
            </div>
          )}

          {/* Price */}
          <div className="space-y-1.5">
            <label className="text-sm font-medium">{t('tariff.price')} <span className="text-destructive">*</span></label>
            <div className="relative">
              <Wallet size={14} className="absolute left-3 top-1/2 -translate-y-1/2 text-muted-foreground" />
              <input type="number" min={0} step="1" required value={form.price}
                onChange={e => setForm(f => ({ ...f, price: e.target.value }))}
                placeholder={t('tariff.egPrice')}
                className="w-full pl-9 pr-3.5 py-2.5 rounded-lg bg-background border border-input text-sm focus:outline-none focus:ring-2 focus:ring-ring" />
            </div>
          </div>

          {/* Live preview */}
          {form.name && form.price && (
            <div className="p-4 rounded-xl border border-primary/30 bg-primary/5 space-y-2">
              <p className="text-[10px] text-primary/70 uppercase tracking-widest font-semibold">{t('tariff.preview')}</p>
              <div className="flex items-center justify-between">
                <div>
                  <p className="font-bold">{form.name}</p>
                  <p className="text-xs text-muted-foreground">
                    {t('general.day', { count: form.duration_days })} ·{' '}
                    {form.type === 'LIMITED_VISITS' && form.visit_limit
                      ? t('tariff.visitCount', { count: Number(form.visit_limit) })
                      : t('tariff.timeDesc')}
                  </p>
                </div>
                <div className="text-right">
                  <p className="text-xl font-black text-primary">{formatNumber(Number(form.price), lang)}</p>
                  <p className="text-xs text-muted-foreground">UZS</p>
                </div>
              </div>
              {perDay !== null && perDay > 0 && (
                <p className="text-xs text-muted-foreground border-t border-border/50 pt-2">
                  ≈ {formatNumber(perDay, lang)} {t('tariff.perDayUnit')}
                </p>
              )}
            </div>
          )}

          {error && (
            <div className="flex items-start gap-2 text-destructive text-sm bg-destructive/10 rounded-lg px-3 py-2">
              ⚠ {error}
            </div>
          )}
        </form>

        {/* Footer */}
        <div className="px-6 py-4 border-t border-border flex gap-3 shrink-0 bg-card">
          <button type="button" onClick={onClose}
            className="flex-1 py-2.5 rounded-xl border border-border text-sm font-medium hover:bg-accent transition-colors">
            {t('general.cancel')}
          </button>
          <button type="submit" form="tariff-form" disabled={submitting}
            className="flex-1 py-2.5 rounded-xl bg-primary text-primary-foreground text-sm font-bold disabled:opacity-60 flex items-center justify-center gap-2 hover:bg-primary/90 transition-colors">
            {submitting ? <Loader2 size={14} className="animate-spin" /> : null}
            {submitting ? t('general.saving') : editTariff ? t('general.save') : t('general.create')}
          </button>
        </div>
      </div>
    </div>
    </Portal>
  );
}

/* ══════════════════════════════════════════════
   TARIFF CARD
══════════════════════════════════════════════ */
function TariffCard({ tariff, onEdit, onToggle }: { tariff: Tariff; onEdit: () => void; onToggle: () => void }) {
  const { t, lang } = useLanguage();
  const priceNum = parseFloat(tariff.price);
  const perDay   = priceNum && tariff.duration_days ? Math.round(priceNum / tariff.duration_days) : null;

  return (
    <div className={`bg-card border rounded-2xl p-5 flex flex-col gap-4 transition-all ${tariff.is_active ? 'border-border hover:border-primary/30 hover:shadow-sm' : 'border-border opacity-50'}`}>
      {/* Top */}
      <div className="flex items-start justify-between gap-2">
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2 mb-1.5">
            <div className={`w-2 h-2 rounded-full shrink-0 ${tariff.is_active ? 'bg-green-500' : 'bg-muted-foreground'}`} />
            <h3 className="font-bold text-base truncate">{tariff.name}</h3>
          </div>
          <span className={`inline-flex items-center gap-1 text-xs px-2 py-0.5 rounded-full font-medium ${tariff.type === 'LIMITED_VISITS' ? 'bg-amber-500/10 text-amber-600' : 'bg-blue-500/10 text-blue-600'}`}>
            {tariff.type === 'LIMITED_VISITS' ? <Hash size={10} /> : <Clock size={10} />}
            {tariff.type === 'LIMITED_VISITS' ? t('tariff.limitedVisits') : t('tariff.timeDesc')}
          </span>
        </div>
        <button onClick={onEdit} className="p-2 rounded-xl hover:bg-accent text-muted-foreground hover:text-foreground transition-colors shrink-0">
          <Pencil size={13} />
        </button>
      </div>

      {/* Stats */}
      <div className="grid grid-cols-3 gap-2 text-center">
        <div className="bg-muted/50 rounded-xl p-2.5">
          <p className="text-[10px] text-muted-foreground mb-0.5">{t('tariff.days')}</p>
          <p className="font-bold text-sm">{tariff.duration_days}</p>
        </div>
        <div className="bg-muted/50 rounded-xl p-2.5">
          <p className="text-[10px] text-muted-foreground mb-0.5">{t('tariff.visits')}</p>
          {tariff.visit_limit
            ? <p className="font-bold text-sm">{tariff.visit_limit}</p>
            : <Infinity size={16} className="mx-auto text-green-500" />
          }
        </div>
        <div className="bg-muted/50 rounded-xl p-2.5">
          <p className="text-[10px] text-muted-foreground mb-0.5">{t('tariff.perDay')}</p>
          <p className="font-bold text-sm">{perDay ? `${(perDay / 1000).toFixed(0)}K` : '—'}</p>
        </div>
      </div>

      {/* Price + toggle */}
      <div className="flex items-center justify-between pt-1 border-t border-border">
        <div>
          <p className="text-[10px] text-muted-foreground">{t('tariff.totalPrice')}</p>
          <p className="text-xl font-black text-primary leading-tight">
            {formatNumber(Number(tariff.price), lang)}
            <span className="text-xs font-normal text-muted-foreground ml-1">UZS</span>
          </p>
        </div>
        <button onClick={onToggle}
          className={`flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs font-semibold transition-colors ${tariff.is_active ? 'bg-green-500/10 text-green-600 hover:bg-red-500/10 hover:text-red-500' : 'bg-muted text-muted-foreground hover:bg-green-500/10 hover:text-green-600'}`}>
          {tariff.is_active ? <ToggleRight size={14} /> : <ToggleLeft size={14} />}
          {tariff.is_active ? t('tariff.statusActive') : t('tariff.statusInactive')}
        </button>
      </div>

      <p className="text-[10px] text-muted-foreground">{t('tariff.created')} {formatDate(tariff.created_at, lang)}</p>
    </div>
  );
}

/* ══════════════════════════════════════════════
   TARIFFS PAGE
══════════════════════════════════════════════ */
export default function TariffsPage() {
  const { t, lang } = useLanguage();
  const [tariffs,    setTariffs]    = useState<Tariff[]>([]);
  const [loading,    setLoading]    = useState(true);
  const [showModal,  setShowModal]  = useState(false);
  const [editTariff, setEditTariff] = useState<Tariff | null>(null);
  const [filter,     setFilter]     = useState<'all' | 'active' | 'inactive' | 'special'>('all');

  const fetchTariffs = useCallback(async () => {
    setLoading(true);
    try { const res = await api.get<Tariff[]>('/tariffs'); setTariffs(res.data); }
    catch {} finally { setLoading(false); }
  }, []);

  useEffect(() => { fetchTariffs(); }, [fetchTariffs]);

  const toggleActive = async (t: Tariff) => {
    try { await api.patch(`/tariffs/${t.id}`, { is_active: !t.is_active }); fetchTariffs(); } catch {}
  };

  const openCreate = () => { setEditTariff(null); setShowModal(true); };
  const openEdit   = (t: Tariff) => { setEditTariff(t); setShowModal(true); };

  const isSpecial = (t: Tariff) => Number(t.price) === 0;

  const filtered = tariffs.filter(t => {
    if (filter === 'special') return isSpecial(t);
    if (isSpecial(t)) return false; // Hide special tariffs from normal views
    if (filter === 'all') return true;
    if (filter === 'active') return t.is_active;
    return !t.is_active;
  });

  const active   = tariffs.filter(t => !isSpecial(t) && t.is_active).length;
  const inactive = tariffs.filter(t => !isSpecial(t) && !t.is_active).length;
  const special  = tariffs.filter(t => isSpecial(t)).length;

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">{t('tariff.title')}</h1>
          <p className="text-xs text-muted-foreground mt-0.5">{t('tariff.activeCount', { active, inactive })}</p>
        </div>
        <button onClick={openCreate}
          className="flex items-center gap-2 px-4 py-2.5 rounded-xl bg-primary text-primary-foreground text-sm font-medium hover:bg-primary/90 shadow-sm hover:shadow-primary/20 hover:shadow-md transition-all">
          <Plus size={15} /> {t('tariff.new')}
        </button>
      </div>

      {/* Summary chips */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
        {([
          { label: t('general.all'),        value: active + inactive, icon: Tag,         color: 'text-blue-500',  bg: 'bg-blue-500/10',  f: 'all'      },
          { label: t('tariff.statusActive'), value: active,           icon: CheckCircle, color: 'text-green-500', bg: 'bg-green-500/10', f: 'active'   },
          { label: t('tariff.statusInactive'), value: inactive,       icon: Zap,         color: 'text-muted-foreground', bg: 'bg-muted', f: 'inactive' },
          { label: t('tariff.special'),     value: special,           icon: Infinity,    color: 'text-purple-500', bg: 'bg-purple-500/10', f: 'special' },
        ] as const).map(s => (
          <button key={s.f} onClick={() => setFilter(s.f as any)}
            className={`flex items-center gap-3 p-3 rounded-xl border bg-card transition-all text-left ${filter === s.f ? 'border-primary ring-2 ring-primary/20' : 'border-border hover:border-primary/30'}`}>
            <div className={`w-9 h-9 rounded-lg ${s.bg} flex items-center justify-center shrink-0`}>
              <s.icon size={15} className={s.color} />
            </div>
            <div>
              <p className="text-xs text-muted-foreground">{s.label}</p>
              <p className="text-lg font-bold">{formatNumber(s.value, lang)}</p>
            </div>
          </button>
        ))}
      </div>

      {/* Cards grid */}
      {loading
        ? (
          <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
            {Array.from({ length: 3 }).map((_, i) => <div key={i} className="skeleton h-64 rounded-2xl" />)}
          </div>
        )
        : filtered.length === 0
          ? (
            <div className="flex flex-col items-center justify-center py-20 gap-3 text-center">
              <Tag size={48} className="text-muted-foreground opacity-20" />
              <p className="font-semibold text-muted-foreground">{t('tariff.notFound')}</p>
              <button onClick={openCreate}
                className="mt-2 flex items-center gap-2 px-4 py-2 rounded-xl bg-primary text-primary-foreground text-sm font-medium hover:bg-primary/90">
                <Plus size={14} /> {t('tariff.createFirst')}
              </button>
            </div>
          )
          : (
            <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
              {filtered.map(t => (
                <TariffCard key={t.id} tariff={t} onEdit={() => openEdit(t)} onToggle={() => toggleActive(t)} />
              ))}
            </div>
          )
      }

      {showModal && (
        <TariffModal editTariff={editTariff} onClose={() => setShowModal(false)} onSaved={fetchTariffs} />
      )}
    </div>
  );
}

/* ══════════════════════════════════════════════
   TARIFF CARD (Moved here logically to keep replacement clean, but wait, the target content was above the function. Let me adjust)
══════════════════════════════════════════════ */
