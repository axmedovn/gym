import type { ReactNode } from 'react';
import {
  CreditCard, Edit, LogIn, LogOut, Plus, RotateCcw,
  ShieldAlert, ShieldCheck, Snowflake, Tag, Trash2, User,
} from 'lucide-react';
import type { DictionaryKey } from '@/lib/i18n';

export interface LogEventConfig {
  labelKey: DictionaryKey;
  icon: ReactNode;
  color: string;
  bg: string;
  category: 'kirish' | 'obuna' | 'admin' | 'other';
}

/** Shared presentation map for access logs and audit-journal rows. */
export const EVENT_CONFIG: Record<string, LogEventConfig> = {
  FACE_VERIFIED:         { labelKey: 'event.faceIn',        icon: <LogIn size={15} />,        color: 'text-green-600',   bg: 'bg-green-500/12',   category: 'kirish' },
  MANUAL_BUTTON:         { labelKey: 'event.manualButton',  icon: <ShieldCheck size={15} />,  color: 'text-amber-600',   bg: 'bg-amber-500/12',   category: 'kirish' },
  DENIED_EXPIRED:        { labelKey: 'event.deniedExpired', icon: <ShieldAlert size={15} />,  color: 'text-red-600',     bg: 'bg-red-500/12',     category: 'kirish' },
  DENIED_UNKNOWN:        { labelKey: 'event.deniedUnknown', icon: <ShieldAlert size={15} />,  color: 'text-red-600',     bg: 'bg-red-500/12',     category: 'kirish' },
  SUBSCRIPTION_CREATED:  { labelKey: 'event.subCreated',    icon: <CreditCard size={15} />,   color: 'text-blue-600',    bg: 'bg-blue-500/12',    category: 'obuna' },
  SUBSCRIPTION_DELETED:  { labelKey: 'event.subDeleted',    icon: <Trash2 size={15} />,       color: 'text-red-600',     bg: 'bg-red-500/12',     category: 'obuna' },
  SUBSCRIPTION_UPDATED:  { labelKey: 'event.subUpdated',    icon: <Edit size={15} />,         color: 'text-orange-600',  bg: 'bg-orange-500/12',  category: 'obuna' },
  SUBSCRIPTION_FROZEN:   { labelKey: 'event.subFrozen',     icon: <Snowflake size={15} />,    color: 'text-sky-600',     bg: 'bg-sky-500/12',     category: 'obuna' },
  SUBSCRIPTION_UNFROZEN: { labelKey: 'event.subUnfrozen',   icon: <RotateCcw size={15} />,    color: 'text-teal-600',    bg: 'bg-teal-500/12',    category: 'obuna' },
  MANUAL_VISIT_ADD:      { labelKey: 'event.visitAdded',    icon: <Plus size={15} />,         color: 'text-indigo-600',  bg: 'bg-indigo-500/12',  category: 'admin' },
  MEMBER_CREATED:        { labelKey: 'event.memberCreated', icon: <User size={15} />,         color: 'text-emerald-600', bg: 'bg-emerald-500/12', category: 'admin' },
  MEMBER_UPDATED:        { labelKey: 'event.memberUpdated', icon: <Edit size={15} />,         color: 'text-orange-600',  bg: 'bg-orange-500/12',  category: 'admin' },
  MEMBER_DELETED:        { labelKey: 'event.memberDeleted', icon: <Trash2 size={15} />,       color: 'text-red-700',     bg: 'bg-red-700/12',     category: 'admin' },
  MEMBER_BLOCKED:        { labelKey: 'event.memberBlocked', icon: <ShieldAlert size={15} />,  color: 'text-red-600',     bg: 'bg-red-500/12',     category: 'admin' },
  MEMBER_UNBLOCKED:      { labelKey: 'event.memberUnblocked', icon: <ShieldCheck size={15} />, color: 'text-green-600',  bg: 'bg-green-500/12',   category: 'admin' },
  TARIFF_CREATED:        { labelKey: 'event.tariffCreated', icon: <Tag size={15} />,          color: 'text-blue-600',    bg: 'bg-blue-500/12',    category: 'admin' },
  TARIFF_UPDATED:        { labelKey: 'event.tariffUpdated', icon: <Edit size={15} />,         color: 'text-orange-600',  bg: 'bg-orange-500/12',  category: 'admin' },
  TARIFF_DELETED:        { labelKey: 'event.tariffDeleted', icon: <Trash2 size={15} />,       color: 'text-red-600',     bg: 'bg-red-500/12',     category: 'admin' },
  AUTO_CHECKOUT:         { labelKey: 'event.autoCheckout',  icon: <LogOut size={15} />,       color: 'text-blue-600',    bg: 'bg-blue-500/12',    category: 'kirish' },
  MANUAL_CHECKOUT:       { labelKey: 'event.manualCheckout', icon: <LogOut size={15} />,      color: 'text-blue-600',    bg: 'bg-blue-500/12',    category: 'kirish' },
};
