import { createContext, useCallback, useContext, useEffect, useMemo, useState, ReactNode } from 'react';
import es from '@/locales/es.json';
import en from '@/locales/en.json';

export type Locale = 'es' | 'en';

const dictionaries: Record<Locale, unknown> = { es, en };
const KEY = 'dlp.locale';

function resolve(dict: unknown, key: string): string {
  const parts = key.split('.');
  let node: any = dict;
  for (const p of parts) {
    node = node?.[p];
    if (node === undefined) return key;
  }
  return typeof node === 'string' ? node : key;
}

interface I18nCtx {
  locale: Locale;
  setLocale: (locale: Locale) => void;
  t: (key: string, vars?: Record<string, string | number>) => string;
}

const Ctx = createContext<I18nCtx | null>(null);

function initialLocale(): Locale {
  const stored = localStorage.getItem(KEY);
  if (stored === 'es' || stored === 'en') return stored;
  return navigator.language?.toLowerCase().startsWith('en') ? 'en' : 'es';
}

export function I18nProvider({ children }: { children: ReactNode }) {
  const [locale, setLocaleState] = useState<Locale>(initialLocale);

  useEffect(() => {
    document.documentElement.lang = locale;
    localStorage.setItem(KEY, locale);
  }, [locale]);

  const setLocale = useCallback((l: Locale) => setLocaleState(l), []);

  const t = useCallback(
    (key: string, vars?: Record<string, string | number>) => {
      let out = resolve(dictionaries[locale], key);
      if (vars) {
        for (const [k, v] of Object.entries(vars)) {
          out = out.replace(new RegExp(`\\{${k}\\}`, 'g'), String(v));
        }
      }
      return out;
    },
    [locale],
  );

  const value = useMemo<I18nCtx>(() => ({ locale, setLocale, t }), [locale, setLocale, t]);

  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function useI18n(): I18nCtx {
  const ctx = useContext(Ctx);
  if (!ctx) throw new Error('useI18n requiere I18nProvider');
  return ctx;
}

/** Atajo para componentes que solo necesitan traducir. */
export function useT() {
  return useI18n().t;
}
