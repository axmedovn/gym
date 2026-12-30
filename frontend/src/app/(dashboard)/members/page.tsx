'use client';
import { useEffect, useState, useCallback, useMemo } from 'react';
import { api, API_BASE_URL } from '@/lib/api';
import { Member, Subscription, Tariff } from '@/lib/types';
import {
  Plus, Search, User, X, Camera, Upload,
  Phone, CreditCard, CheckCircle2, Loader2, Users,
  Percent, ChevronRight, AlertTriangle,
} from 'lucide-react';
import { getStatusColor, formatDate, formatMoney, todayTashkent } from '@/lib/utils';
import Link from 'next/link';
import { WebcamCapture } from '@/components/webcam-capture';
import { Portal } from '@/components/portal';
import { useRouter } from 'next/navigation';
import { useLanguage, localizeApiError } from '@/lib/i18n';

/* ══════════════════════════════════════════════════════════
   REGISTRATION WIZARD
══════════════════════════════════════════════════════════ */

/** Calendar days left until a YYYY-MM-DD date, in Tashkent wall-clock terms. */
function daysUntilDate(dateStr: string): number {
  const [y, m, d] = dateStr.split('-').map(Number);
  const target = Date.UTC(y, m - 1, d);
  const [ty, tm, td] = todayTashkent().split('-').map(Number);
  const today = Date.UTC(ty, tm - 1, td);
  return Math.round((target - today) / 86_400_000);
}

type Step = 'info' | 'photo' | 'subscription' | 'done';

interface RegForm {
  full_name: string; phone: string;
  photoFile: File | null; tariff_id: string;
  start_date: string; discount_percent: number; payment_method: string;
}

function StepDot({ n, active, done }: { n: number; active: boolean; done: boolean }) {
  return (
    <div className={`w-8 h-8 rounded-full flex items-center justify-center text-xs font-bold shrink-0 border-2 transition-colors ${done ? 'bg-primary border-primary text-white' : active ? 'border-primary text-primary bg-primary/10' : 'border-border text-muted-foreground'}`}>
      {done ? <CheckCircle2 size={14} /> : n}
    </div>
  );
}

function RegisterModal({ tariffs, onClose, onDone }: { tariffs: Tariff[]; onClose: () => void; onDone: () => void }) {
  const { t, lang } = useLanguage();
  const [step, setStep] = useState<Step>('info');
  const [form, setForm] = useState<RegForm>({
    full_name: '', phone: '',
    photoFile: null, tariff_id: '',
    start_date: todayTashkent(),
    discount_percent: 0,
    payment_method: 'CASH',
  });
  const [preview,       setPreview]       = useState<string | null>(null);
  const [useWebcam,     setUseWebcam]     = useState(false);
  const [secureContext, setSecureContext] = useState(false);
  const [submitting,    setSubmitting]    = useState(false);
  const [error,         setError]         = useState('');
  const [createdId,     setCreatedId]     = useState<string | null>(null);

  // getUserMedia (webcam capture) only works on HTTPS or localhost.  A phone
  // opening the app over plain HTTP must use the photo upload instead.
  useEffect(() => { setSecureContext(window.isSecureContext); }, []);

  const steps: { id: Step; label: string }[] = [
    { id: 'info',         label: t('reg.step1')   },
    { id: 'photo',        label: t('reg.step2')   },
    { id: 'subscription', label: t('reg.step3') },
    { id: 'done',         label: t('reg.step4')         },
  ];
  const idx = steps.findIndex(s => s.id === step);

  const setFile = (f: File) => { setForm(p => ({ ...p, photoFile: f })); setPreview(URL.createObjectURL(f)); };

  const submitAll = async () => {
    setSubmitting(true); setError('');
    try {
      const fd = new FormData();
      fd.append('full_name', form.full_name);
      fd.append('phone', form.phone);
      if (form.photoFile) fd.append('photo', form.photoFile);
      const res = await api.post<Member>('/members', fd, { headers: { 'Content-Type': 'multipart/form-data' } });
      const memberId = res.data.id;
      setCreatedId(memberId);
      if (form.tariff_id) {
        await api.post('/subscriptions', {
          member_id: memberId,
          tariff_id: form.tariff_id,
          start_date: form.start_date,
          discount_percent: form.discount_percent,
          payment_method: form.payment_method,
        });
      }
      setStep('done'); onDone();
    } catch (err: unknown) {
      const e = err as { response?: { data?: { detail?: string } } };
      setError(localizeApiError(e.response?.data?.detail, lang, t('reg.registerError')));
    } finally { setSubmitting(false); }
  };

  const selectedTariff = tariffs.find(t => t.id === form.tariff_id);
  const rawPrice       = selectedTariff ? parseFloat(selectedTariff.price) : 0;
  const discountedPrice = rawPrice * (1 - form.discount_percent / 100);

  return (
    <Portal>
    <div className="fixed inset-0 z-[9999] flex items-center justify-center p-2 sm:p-4 bg-black/70 backdrop-blur-sm">
      <div className="bg-card border border-border rounded-2xl w-full max-w-md shadow-2xl flex flex-col overflow-hidden" style={{ maxHeight: 'calc(100dvh - 1rem)' }}>

        {/* ── Modal header ── */}
        <div className="flex items-center justify-between px-6 py-4 border-b border-border shrink-0">
          <div className="flex items-center gap-2">
            <Users size={17} className="text-primary" />
            <h2 className="font-bold">{t('reg.header')}</h2>
          </div>
          <button onClick={onClose} className="p-1.5 rounded-lg hover:bg-accent transition-colors text-muted-foreground">
            <X size={17} />
          </button>
        </div>

        {/* ── Step bar ── */}
        <div className="px-6 py-3 border-b border-border shrink-0">
          <div className="flex items-center gap-0">
            {steps.map((s, i) => (
              <div key={s.id} className="flex items-center flex-1">
                <div className="flex flex-col items-center">
                  <StepDot n={i + 1} active={i === idx} done={i < idx} />
                  <span className={`text-[9px] mt-1 font-medium whitespace-nowrap ${i === idx ? 'text-primary' : 'text-muted-foreground'}`}>{s.label}</span>
                </div>
                {i < steps.length - 1 && (
                  <div className={`flex-1 h-px mx-2 mb-4 ${i < idx ? 'bg-primary' : 'bg-border'}`} />
                )}
              </div>
            ))}
          </div>
        </div>

        {/* ── Content ── */}
        <div className="flex-1 overflow-y-auto px-6 py-5 min-h-0">

          {/* STEP 1 – {t('reg.step1')} */}
          {step === 'info' && (
            <form id="info-form" onSubmit={e => { e.preventDefault(); setStep('photo'); }} className="space-y-4">
              <div className="space-y-1.5">
                <label className="text-sm font-medium">{t('reg.fullName')} <span className="text-destructive">*</span></label>
                <div className="relative">
                  <User size={14} className="absolute left-3 top-1/2 -translate-y-1/2 text-muted-foreground" />
                  <input required value={form.full_name} onChange={e => setForm(f => ({ ...f, full_name: e.target.value }))}
                    placeholder={t('reg.namePlaceholder')}
                    className="w-full pl-9 pr-3 py-2.5 rounded-lg bg-background border border-input text-sm focus:outline-none focus:ring-2 focus:ring-ring" />
                </div>
              </div>
              <div className="space-y-1.5">
                <label className="text-sm font-medium">{t('reg.phone')} <span className="text-destructive">*</span></label>
                <div className="relative">
                  <Phone size={14} className="absolute left-3 top-1/2 -translate-y-1/2 text-muted-foreground" />
                  <input required type="tel" inputMode="tel" autoComplete="tel"
                    pattern="[+0-9\(\)\- ]{5,30}" title={t('reg.phoneTitle')}
                    value={form.phone} onChange={e => setForm(f => ({ ...f, phone: e.target.value }))}
                    placeholder="+998 90 123 45 67"
                    className="w-full pl-9 pr-3 py-2.5 rounded-lg bg-background border border-input text-sm focus:outline-none focus:ring-2 focus:ring-ring" />
                </div>
              </div>
            </form>
          )}

          {/* STEP 2 – {t('reg.step2')} */}
          {step === 'photo' && (
            <div className="space-y-4">
              <p className="text-sm text-muted-foreground">{t('reg.uploadTitle')}</p>
              {/* Toggle */}
              <div className={`grid gap-2 ${secureContext ? 'grid-cols-2' : 'grid-cols-1'}`}>
                {([['upload', Upload, t('reg.uploadBtn')], ['webcam', Camera, t('reg.webcamBtn')]] as const)
                  .filter(([mode]) => mode !== 'webcam' || secureContext)
                  .map(([mode, Icon, label]) => (
                  <button key={mode} type="button"
                    onClick={() => setUseWebcam(mode === 'webcam')}
                    className={`flex items-center justify-center gap-2 py-2.5 rounded-xl border text-sm font-medium transition-colors ${(mode === 'webcam') === useWebcam ? 'border-primary bg-primary/8 text-primary' : 'border-border text-muted-foreground hover:bg-accent'}`}>
                    <Icon size={15} /> {label}
                  </button>
                ))}
              </div>
              {!secureContext && (
                <p className="text-[11px] text-amber-600 dark:text-amber-400">
                  {t('reg.httpsNote')}
                </p>
              )}

              {/* Preview */}
              {preview && (
                <div className="relative w-28 h-28 rounded-xl overflow-hidden border border-border mx-auto">
                  <img src={preview} alt={t('reg.previewAlt')} className="w-full h-full object-cover" />
                  <button onClick={() => { setPreview(null); setForm(f => ({ ...f, photoFile: null })); }}
                    className="absolute top-1 right-1 w-6 h-6 rounded-full bg-black/60 flex items-center justify-center text-white">
                    <X size={11} />
                  </button>
                </div>
              )}

              {!useWebcam ? (
                <label className={`flex flex-col items-center gap-2 p-6 border-2 border-dashed rounded-xl cursor-pointer hover:border-primary/50 hover:bg-primary/5 transition-colors ${preview ? 'border-green-500/40' : 'border-border'}`}>
                  <Upload size={24} className="text-muted-foreground" />
                  <p className="text-sm font-medium text-center">{preview ? t('reg.changePhoto') : t('reg.clickUpload')}</p>
                  <p className="text-xs text-muted-foreground">{t('reg.fileHint')}</p>
                  <input type="file" accept="image/*" className="hidden" onChange={e => { if (e.target.files?.[0]) setFile(e.target.files[0]); }} />
                </label>
              ) : (
                <WebcamCapture onCapture={f => { setFile(f); setUseWebcam(false); }} />
              )}

              {!form.photoFile && (
                <p className="text-xs text-muted-foreground text-center">{t('reg.photoOpt')}</p>
              )}
            </div>
          )}

          {/* STEP 3 – {t('reg.step3')} + {t('reg.discount')} */}
          {step === 'subscription' && (
            <div className="space-y-4">
              <p className="text-sm text-muted-foreground">{t('reg.choosePlan')}</p>

              {/* Tariff selector */}
              <div className="space-y-2">
                <label className="text-sm font-medium flex items-center gap-1.5">
                  <CreditCard size={14} className="text-muted-foreground" /> {t('reg.selectTariff')}
                </label>

                {/* {t('reg.noSub')} option */}
                <button type="button" onClick={() => setForm(f => ({ ...f, tariff_id: '', discount_percent: 0 }))}
                  className={`w-full flex items-center gap-3 p-3 rounded-xl border text-left transition-colors ${!form.tariff_id ? 'border-primary bg-primary/5' : 'border-border hover:bg-accent/50'}`}>
                  <div className={`w-4 h-4 rounded-full border-2 flex items-center justify-center shrink-0 ${!form.tariff_id ? 'border-primary bg-primary' : 'border-muted-foreground'}`}>
                    {!form.tariff_id && <div className="w-1.5 h-1.5 rounded-full bg-white" />}
                  </div>
                  <div>
                    <p className="text-sm font-medium">{t('reg.noSub')}</p>
                    <p className="text-xs text-muted-foreground">{t('reg.assignLater')}</p>
                  </div>
                </button>

                {tariffs.map(tariff => (
                  <button key={tariff.id} type="button" onClick={() => setForm(f => ({ ...f, tariff_id: tariff.id }))}
                    className={`w-full flex items-center gap-3 p-3 rounded-xl border text-left transition-colors ${form.tariff_id === tariff.id ? 'border-primary bg-primary/5' : 'border-border hover:bg-accent/50'}`}>
                    <div className={`w-4 h-4 rounded-full border-2 flex items-center justify-center shrink-0 ${form.tariff_id === tariff.id ? 'border-primary bg-primary' : 'border-muted-foreground'}`}>
                      {form.tariff_id === tariff.id && <div className="w-1.5 h-1.5 rounded-full bg-white" />}
                    </div>
                    <div className="flex-1 min-w-0">
                      <div className="flex items-center justify-between gap-2">
                        <p className="text-sm font-semibold">{tariff.name}</p>
                        <p className="text-sm font-bold text-primary shrink-0">{formatMoney(Number(tariff.price), lang)}</p>
                      </div>
                      <p className="text-xs text-muted-foreground">
                        {t('general.day', { count: tariff.duration_days })} · {tariff.visit_limit
                          ? t('member.visitCount', { count: tariff.visit_limit })
                          : t('reg.unlimitedVisits')}
                      </p>
                    </div>
                  </button>
                ))}
              </div>

              {/* Show start date + discount only if tariff selected */}
              {form.tariff_id && (
                <>
                  <div className="space-y-1.5">
                    <label className="text-sm font-medium">{t('reg.startDate')}</label>
                    <input type="date" value={form.start_date}
                      onChange={e => setForm(f => ({ ...f, start_date: e.target.value }))}
                      className="w-full px-3 py-2.5 rounded-lg bg-background border border-input text-sm focus:outline-none focus:ring-2 focus:ring-ring" />
                  </div>

                  {/* {t('reg.discount')} */}
                  <div className="space-y-1.5">
                    <label className="text-sm font-medium flex items-center gap-1.5">
                      <Percent size={13} className="text-muted-foreground" /> {t('reg.discount')}
                    </label>
                    <div className="flex gap-2">
                      {[0, 5, 10, 15, 20, 25, 50].map(d => (
                        <button key={d} type="button"
                          onClick={() => setForm(f => ({ ...f, discount_percent: d }))}
                          className={`flex-1 py-1.5 rounded-lg text-xs font-semibold border transition-colors ${form.discount_percent === d ? 'border-primary bg-primary/10 text-primary' : 'border-border text-muted-foreground hover:bg-accent'}`}>
                          {d === 0 ? t('reg.none') : `${d}%`}
                        </button>
                      ))}
                    </div>
                    <div className="relative">
                      <Percent size={13} className="absolute left-3 top-1/2 -translate-y-1/2 text-muted-foreground" />
                      <input type="number" min={0} max={100}
                        value={form.discount_percent}
                        onChange={e => setForm(f => ({ ...f, discount_percent: Math.min(100, Math.max(0, Number(e.target.value))) }))}
                        className="w-full pl-9 pr-3 py-2 rounded-lg bg-background border border-input text-sm focus:outline-none focus:ring-2 focus:ring-ring" />
                    </div>
                  </div>

                  {/* To'lov turi */}
                  <div className="space-y-1.5">
                    <label className="text-sm font-medium">{t('reg.paymentType')}</label>
                    <div className="grid grid-cols-2 gap-2">
                      {(['CASH', 'CARD', 'CLICK', 'PAYME'] as const).map(m => (
                        <button key={m} type="button"
                          onClick={() => setForm(f => ({ ...f, payment_method: m }))}
                          className={`py-2 rounded-lg text-xs font-semibold border transition-colors ${
                            form.payment_method === m
                              ? 'border-primary bg-primary/10 text-primary'
                              : 'border-border hover:bg-accent text-muted-foreground'
                          }`}
                        >
                          {m === 'CASH' ? t('reg.paymentCash') : m === 'CARD' ? t('reg.paymentCard') : m === 'CLICK' ? t('reg.paymentClick') : t('reg.paymentPayme')}
                        </button>
                      ))}
                    </div>
                  </div>

                  {/* Price summary */}
                  <div className="p-3 rounded-xl bg-muted/50 border border-border text-sm">
                    <div className="flex justify-between mb-1">
                      <span className="text-muted-foreground">{t('reg.tPrice')}</span>
                      <span>{formatMoney(rawPrice, lang)}</span>
                    </div>
                    {form.discount_percent > 0 && (
                      <div className="flex justify-between mb-1 text-green-600">
                        <span>{t('reg.discount')} ({form.discount_percent}%)</span>
                        <span>-{formatMoney(rawPrice * form.discount_percent / 100, lang)}</span>
                      </div>
                    )}
                    <div className="flex justify-between font-bold border-t border-border pt-1 mt-1">
                      <span>{t('reg.toPay')}</span>
                      <span className="text-primary">{formatMoney(discountedPrice, lang)}</span>
                    </div>
                    {selectedTariff && form.start_date && (() => {
                      // Dates are inclusive: a 30-day plan starting today ends
                      // on day 30, not day 31.
                      const end = new Date(`${form.start_date}T00:00:00`);
                      end.setDate(end.getDate() + Math.max(1, selectedTariff.duration_days) - 1);
                      const endKey = `${end.getFullYear()}-${String(end.getMonth() + 1).padStart(2, '0')}-${String(end.getDate()).padStart(2, '0')}`;
                      return (
                        <p className="text-xs text-muted-foreground mt-1">
                          {t('reg.ends')} {formatDate(endKey, lang)}
                        </p>
                      );
                    })()}
                  </div>
                </>
              )}

              {error && (
                <div className="flex items-start gap-2 text-destructive text-sm bg-destructive/10 rounded-lg px-3 py-2">
                  ⚠ {error}
                </div>
              )}
            </div>
          )}

          {/* STEP 4 – {t('reg.step4')} */}
          {step === 'done' && (
            <div className="flex flex-col items-center justify-center gap-4 py-8 text-center">
              <div className="w-16 h-16 rounded-full bg-green-500/10 flex items-center justify-center">
                <CheckCircle2 className="text-green-500" size={36} />
              </div>
              <div>
                <h3 className="text-lg font-bold">{t('reg.success')}</h3>
                <p className="text-sm text-muted-foreground mt-1">{form.full_name} {t('reg.successMsg')}</p>
                {form.tariff_id && (
                  <p className="text-xs text-green-600 mt-1">
                    ✓ {t('reg.subAssigned')}{form.discount_percent > 0 ? ` (${form.discount_percent}% ${t('reg.discount').toLowerCase()})` : ''}
                  </p>
                )}
                {form.photoFile && <p className="text-xs text-green-600">{t('reg.photoSaved')}</p>}
              </div>
              <div className="flex gap-3 mt-2">
                {createdId && (
                  <Link href={`/members/detail?id=${createdId}`} onClick={onClose}
                    className="px-4 py-2 rounded-xl bg-primary text-primary-foreground text-sm font-medium hover:bg-primary/90">
                    {t('reg.viewProfile')}
                  </Link>
                )}
                <button onClick={onClose} className="px-4 py-2 rounded-xl border border-border text-sm hover:bg-accent">{t('general.close')}</button>
              </div>
            </div>
          )}
        </div>

        {/* ── Footer ── */}
        {step !== 'done' && (
          <div className="px-6 py-4 border-t border-border flex items-center justify-between shrink-0 bg-card">
            <button
              onClick={() => { if (step === 'info') onClose(); if (step === 'photo') setStep('info'); if (step === 'subscription') setStep('photo'); }}
              className="px-4 py-2 rounded-xl border border-border text-sm hover:bg-accent transition-colors">
              {step === 'info' ? t('general.cancel') : `← ${t('general.back')}`}
            </button>

            {step === 'info' && (
              <button type="submit" form="info-form"
                className="px-5 py-2 rounded-xl bg-primary text-primary-foreground text-sm font-medium hover:bg-primary/90">
                {t('general.next')} →
              </button>
            )}
            {step === 'photo' && (
              <button onClick={() => setStep('subscription')}
                className="px-5 py-2 rounded-xl bg-primary text-primary-foreground text-sm font-medium hover:bg-primary/90">
                {t('general.next')} →
              </button>
            )}
            {step === 'subscription' && (
              <button onClick={submitAll} disabled={submitting}
                className="px-5 py-2 rounded-xl bg-primary text-primary-foreground text-sm font-medium hover:bg-primary/90 disabled:opacity-60 flex items-center gap-2">
                {submitting ? <Loader2 size={14} className="animate-spin" /> : null}
                {submitting ? t('reg.registering') : t('reg.registerBtn')}
              </button>
            )}
          </div>
        )}
      </div>
    </div>
    </Portal>
  );
}


/* ══════════════════════════════════════════════════════════
   MEMBERS PAGE
══════════════════════════════════════════════════════════ */
export default function MembersPage() {
  const router = useRouter();
  const { t, lang } = useLanguage();
  // Unfiltered-by-status list so the quick-filter counters do not collapse to
  // zero when one status filter is active.
  const [allMembers,   setAllMembers]   = useState<Member[]>([]);
  const [tariffs,      setTariffs]      = useState<Tariff[]>([]);
  const [subs,         setSubs]         = useState<Subscription[]>([]);
  const [loading,      setLoading]      = useState(true);
  const [search,       setSearch]       = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [visibleCount, setVisibleCount] = useState(100);
  const [showModal,    setShowModal]    = useState(false);

  useEffect(() => { setVisibleCount(100); }, [search, statusFilter]);

  const fetchMembers = useCallback(async () => {
    setLoading(true);
    try {
      const params: Record<string, string> = {};
      if (search) params.search = search;
      const [mRes, tRes, sRes] = await Promise.all([
        api.get<Member[]>('/members', { params }),
        api.get<Tariff[]>('/tariffs'),
        api.get<Subscription[]>('/subscriptions').catch(() => ({ data: [] })),
      ]);
      setAllMembers(mRes.data);
      setTariffs(tRes.data);
      setSubs(sRes.data);
    } catch {} finally { setLoading(false); }
  }, [search]);

  useEffect(() => { fetchMembers(); }, [fetchMembers]);

  // The subscription that currently grants access (start <= today <= end).
  // A member can have historical and queued rows too, so pick the latest end.
  const activeSubByMember = useMemo(() => {
    const map = new Map<string, Subscription>();
    const today = todayTashkent();
    for (const sub of subs) {
      if (!sub.is_active) continue;
      if (sub.start_date > today || sub.end_date < today) continue;
      const current = map.get(sub.member_id);
      if (!current || sub.end_date > current.end_date) map.set(sub.member_id, sub);
    }
    return map;
  }, [subs]);

  // Expiring within 7 calendar days (today included).
  const expiringIds = useMemo(() => {
    const ids = new Set<string>();
    activeSubByMember.forEach((sub, memberId) => {
      if (daysUntilDate(sub.end_date) <= 7) ids.add(memberId);
    });
    return ids;
  }, [activeSubByMember]);

  const visibleMembers = useMemo(() => {
    if (statusFilter === 'EXPIRING') return allMembers.filter(m => expiringIds.has(m.id));
    if (statusFilter) return allMembers.filter(m => m.status === statusFilter);
    return allMembers;
  }, [allMembers, statusFilter, expiringIds]);

  const statusCounts = {
    ACTIVE:   allMembers.filter(m => m.status === 'ACTIVE').length,
    FROZEN:   allMembers.filter(m => m.status === 'FROZEN').length,
    EXPIRED:  allMembers.filter(m => m.status === 'EXPIRED').length,
    EXPIRING: allMembers.filter(m => expiringIds.has(m.id)).length,
  };

  const tariffName = (sub?: Subscription) =>
    sub?.tariff_name || (sub ? tariffs.find(x => x.id === sub.tariff_id)?.name : '') || '';
  const isVipSub = (sub?: Subscription) => {
    const trf = sub ? tariffs.find(x => x.id === sub.tariff_id) : undefined;
    return !!trf && Number(trf.price) === 0;
  };
  const statusLabel = (m: Member, isVip: boolean) =>
    isVip && m.status === 'ACTIVE' ? t('members.vip')
      : m.status === 'ACTIVE' ? t('general.active')
      : m.status === 'EXPIRED' ? t('general.expired')
      : m.status === 'FROZEN' ? t('general.frozen')
      : m.status === 'BLOCKED' ? t('general.blocked')
      : t('general.unknown');
  const statusClass = (m: Member, isVip: boolean) =>
    isVip && m.status === 'ACTIVE' ? 'bg-purple-500/10 text-purple-500' : getStatusColor(m.status);

  return (
    <div className="space-y-5">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">{t('members.title')}</h1>
          <p className="text-xs text-muted-foreground mt-0.5">{allMembers.length} {t('general.total')}</p>
        </div>
        <button onClick={() => setShowModal(true)}
          className="flex items-center gap-2 px-4 py-2.5 rounded-xl bg-primary text-primary-foreground text-sm font-medium hover:bg-primary/90 shadow-sm hover:shadow-primary/20 hover:shadow-md transition-all">
          <Plus size={15} /> {t('members.register')}
        </button>
      </div>

      {/* Status quick-filters */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 sm:gap-3">
        {[
          { label: t('general.active'),  value: statusCounts.ACTIVE,  color: 'text-green-500', bg: 'bg-green-500/10', filter: 'ACTIVE' },
          { label: t('general.frozen'),  value: statusCounts.FROZEN,  color: 'text-sky-500',   bg: 'bg-sky-500/10',   filter: 'FROZEN' },
          { label: t('general.expired'), value: statusCounts.EXPIRED, color: 'text-red-500',   bg: 'bg-red-500/10',   filter: 'EXPIRED' },
          { label: t('general.expiring'),value: statusCounts.EXPIRING,color: 'text-amber-500', bg: 'bg-amber-500/10', filter: 'EXPIRING' },
        ].map(s => (
          <button key={s.label} onClick={() => setStatusFilter(statusFilter === s.filter ? '' : s.filter)}
            className={`flex items-center gap-2.5 p-2.5 sm:p-3 rounded-xl border text-left transition-all bg-card ${statusFilter === s.filter ? 'border-primary ring-2 ring-primary/20' : 'border-border hover:border-primary/30'}`}>
            <div className={`w-8 h-8 sm:w-9 sm:h-9 rounded-lg ${s.bg} flex items-center justify-center shrink-0`}>
              <span className={`text-sm font-bold ${s.color}`}>{s.value}</span>
            </div>
            <span className="text-xs sm:text-sm font-medium leading-tight">{s.label}</span>
          </button>
        ))}
      </div>

      {statusCounts.EXPIRING > 0 && statusFilter !== 'EXPIRING' && (
        <button onClick={() => setStatusFilter('EXPIRING')}
          className="w-full flex items-center gap-2.5 px-3 py-2.5 rounded-xl border border-amber-500/30 bg-amber-500/10 text-left text-amber-700 dark:text-amber-400">
          <AlertTriangle size={16} className="shrink-0" />
          <span className="text-xs sm:text-sm flex-1 font-medium">
            {t('members.expiringBanner', { count: statusCounts.EXPIRING })}
          </span>
          <ChevronRight size={15} className="shrink-0" />
        </button>
      )}

      {/* Search */}
      <div className="relative">
        <Search size={15} className="absolute left-3 top-1/2 -translate-y-1/2 text-muted-foreground" />
        <input type="text" placeholder={t('general.search')}
          value={search} onChange={e => setSearch(e.target.value)}
          className="w-full pl-9 pr-10 py-2.5 rounded-xl bg-card border border-border text-sm focus:outline-none focus:ring-2 focus:ring-ring" />
        {(search || statusFilter) && (
          <button onClick={() => { setSearch(''); setStatusFilter(''); }}
            className="absolute right-3 top-1/2 -translate-y-1/2 text-muted-foreground hover:text-foreground">
            <X size={15} />
          </button>
        )}
      </div>

      {/* Mobile: one card per member (status and subscription stay visible) */}
      <div className="md:hidden space-y-2.5">
        {loading
          ? Array.from({ length: 4 }).map((_, i) => (
            <div key={i} className="bg-card border border-border rounded-xl p-3 flex items-center gap-3">
              <div className="skeleton w-11 h-11 rounded-full shrink-0" />
              <div className="flex-1 space-y-2">
                <div className="skeleton h-4 w-32 rounded" />
                <div className="skeleton h-3 w-24 rounded" />
                <div className="skeleton h-3 w-40 rounded" />
              </div>
            </div>
          ))
          : visibleMembers.length === 0
            ? (
              <div className="py-14 text-center bg-card border border-dashed border-border rounded-xl">
                <Users size={36} className="mx-auto mb-3 text-muted-foreground opacity-20" />
                <p className="text-muted-foreground font-medium text-sm">{t('members.notFound')}</p>
                {(search || statusFilter) && <p className="text-xs text-muted-foreground mt-1">{t('members.tryAdjust')}</p>}
              </div>
            )
            : visibleMembers.slice(0, visibleCount).map(m => {
                const sub = activeSubByMember.get(m.id);
                const vip = isVipSub(sub);
                const daysLeft = sub ? daysUntilDate(sub.end_date) : null;
                return (
                  <button key={m.id} onClick={() => router.push(`/members/detail?id=${m.id}`)}
                    className="w-full text-left bg-card border border-border rounded-xl p-3 flex items-start gap-3 hover:border-primary/30 active:bg-accent/40 transition-colors">
                    <div className="w-11 h-11 rounded-full overflow-hidden bg-muted border border-border shrink-0">
                      {m.photo_url
                        ? <img src={`${API_BASE_URL}${m.photo_url}`} alt={m.full_name} className="w-full h-full object-cover" />
                        : <div className="w-full h-full flex items-center justify-center text-sm font-bold text-muted-foreground">{m.full_name.charAt(0)}</div>
                      }
                    </div>
                    <div className="flex-1 min-w-0">
                      <div className="flex items-start justify-between gap-2">
                        <div className="min-w-0">
                          <p className="font-semibold text-sm text-foreground truncate">{m.full_name}</p>
                          <p className="text-xs text-muted-foreground">{m.phone}</p>
                        </div>
                        <span className={`shrink-0 px-2 py-0.5 rounded-full text-[10px] font-semibold ${statusClass(m, vip)}`}>
                          {statusLabel(m, vip)}
                        </span>
                      </div>

                      {sub ? (
                        <div className="mt-2 space-y-0.5">
                          <div className="flex flex-wrap items-center gap-x-2 gap-y-0.5 text-[11px]">
                            <span className="font-semibold text-foreground">{tariffName(sub)}</span>
                            <span className={daysLeft !== null && daysLeft <= 7 ? 'text-amber-500 font-semibold' : 'text-muted-foreground'}>
                              {daysLeft === 0 ? t('members.expiresToday') : t('members.daysLeft', { count: daysLeft ?? 0 })}
                            </span>
                            {sub.remaining_visits !== null && (
                              <span className="text-muted-foreground">• {t('members.visitsLeft', { count: sub.remaining_visits })}</span>
                            )}
                          </div>
                          <p className="text-[10px] text-muted-foreground">
                            {t('members.expiresOn')}: {formatDate(sub.end_date, lang)}
                          </p>
                        </div>
                      ) : (
                        <p className="mt-2 text-[11px] text-muted-foreground">{t('members.noSubscription')}</p>
                      )}
                    </div>
                    <ChevronRight size={16} className="shrink-0 text-muted-foreground/50 mt-1" />
                  </button>
                );
              })
        }
      </div>

      {/* Desktop table */}
      <div className="hidden md:block bg-card border border-border rounded-xl overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-border bg-muted/30">
                {[t('members.col.name'), t('members.col.phone'), t('members.col.subscription'), t('members.col.status'), t('members.col.joined')].map((h, i) => (
                  <th key={i} className={`text-left px-4 py-3 text-xs font-semibold text-muted-foreground uppercase tracking-wider ${i === 4 ? 'hidden lg:table-cell' : ''}`}>{h}</th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {loading
                ? Array.from({ length: 5 }).map((_, i) => (
                  <tr key={i}>
                    <td className="px-4 py-3"><div className="skeleton h-8 w-40 rounded" /></td>
                    <td className="px-4 py-3"><div className="skeleton h-4 w-28 rounded" /></td>
                    <td className="px-4 py-3"><div className="skeleton h-8 w-36 rounded" /></td>
                    <td className="px-4 py-3"><div className="skeleton h-5 w-16 rounded-full" /></td>
                    <td className="px-4 py-3 hidden lg:table-cell"><div className="skeleton h-4 w-20 rounded" /></td>
                  </tr>
                ))
                : visibleMembers.length === 0
                  ? (
                    <tr>
                      <td colSpan={5} className="py-16 text-center">
                        <Users size={40} className="mx-auto mb-3 text-muted-foreground opacity-20" />
                        <p className="text-muted-foreground font-medium">{t('members.notFound')}</p>
                        {(search || statusFilter) && <p className="text-xs text-muted-foreground mt-1">{t('members.tryAdjust')}</p>}
                      </td>
                    </tr>
                  )
                  : visibleMembers.slice(0, visibleCount).map(m => {
                      const sub = activeSubByMember.get(m.id);
                      const vip = isVipSub(sub);
                      const daysLeft = sub ? daysUntilDate(sub.end_date) : null;

                      return (
                        <tr key={m.id} onClick={() => router.push(`/members/detail?id=${m.id}`)} className="hover:bg-accent/40 transition-colors group cursor-pointer">
                          <td className="px-4 py-3">
                            <div className="flex items-center gap-3">
                              <div className="w-8 h-8 rounded-full overflow-hidden bg-muted border border-border shrink-0">
                                {m.photo_url
                                  ? <img src={`${API_BASE_URL}${m.photo_url}`} alt={m.full_name} className="w-full h-full object-cover" />
                                  : <div className="w-full h-full flex items-center justify-center text-xs font-bold text-muted-foreground">{m.full_name.charAt(0)}</div>
                                }
                              </div>
                              <div className="flex items-center gap-2">
                                <span className="font-medium text-foreground group-hover:text-primary transition-colors">{m.full_name}</span>
                                {m.is_inside && (
                                  <span className="inline-flex items-center gap-1 px-1.5 py-0.5 rounded-full text-[10px] font-bold bg-emerald-500/10 text-emerald-500 border border-emerald-500/30">
                                    <span className="w-1.5 h-1.5 rounded-full bg-emerald-500 animate-pulse"></span>
                                    {t('members.inGym')}
                                  </span>
                                )}
                              </div>
                            </div>
                          </td>
                          <td className="px-4 py-3 text-muted-foreground">{m.phone}</td>
                          <td className="px-4 py-3">
                            {sub ? (
                              <div className="space-y-0.5">
                                <p className="text-xs font-medium text-foreground">{tariffName(sub)}</p>
                                <p className={`text-[11px] ${daysLeft !== null && daysLeft <= 7 ? 'text-amber-500 font-semibold' : 'text-muted-foreground'}`}>
                                  {daysLeft === 0 ? t('members.expiresToday') : t('members.daysLeft', { count: daysLeft ?? 0 })}
                                  {sub.remaining_visits !== null ? ` · ${t('members.visitsLeft', { count: sub.remaining_visits })}` : ''}
                                </p>
                                <p className="text-[10px] text-muted-foreground">{formatDate(sub.end_date, lang)}</p>
                              </div>
                            ) : (
                              <span className="text-xs text-muted-foreground">{t('members.noSubscription')}</span>
                            )}
                          </td>
                          <td className="px-4 py-3">
                            <span className={`px-2.5 py-0.5 rounded-full text-xs font-semibold ${statusClass(m, vip)}`}>{statusLabel(m, vip)}</span>
                          </td>
                          <td className="px-4 py-3 text-xs text-muted-foreground hidden lg:table-cell">{formatDate(m.created_at, lang)}</td>
                        </tr>
                      );
                    })
              }
            </tbody>
          </table>
        </div>
      </div>

      {!loading && visibleCount < visibleMembers.length && (
        <div className="flex justify-center">
          <button
            onClick={() => setVisibleCount(p => p + 100)}
            className="px-6 py-2 bg-muted hover:bg-muted/80 text-sm font-medium rounded-xl transition-colors"
          >
            {t('members.showMore', { count: visibleMembers.length - visibleCount })}
          </button>
        </div>
      )}

      {showModal && (
        <RegisterModal tariffs={tariffs} onClose={() => setShowModal(false)} onDone={fetchMembers} />
      )}
    </div>
  );
}




