'use client';
import { useEffect, useState } from 'react';
import { createPortal } from 'react-dom';

/**
 * Renders children directly into document.body via a React portal.
 * This escapes any CSS stacking context created by parent elements
 * (transforms, animations, overflow, backdrop-filter, etc.) so that
 * modals/overlays always cover the full viewport.
 */
export function Portal({ children }: { children: React.ReactNode }) {
  const [mounted, setMounted] = useState(false);
  useEffect(() => { setMounted(true); }, []);
  if (!mounted) return null;
  return createPortal(children, document.body);
}
