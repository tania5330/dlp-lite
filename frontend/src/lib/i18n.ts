import es from '@/locales/es.json';

const dictionaries = { es } as const;
let current: keyof typeof dictionaries = 'es';

export function setLocale(locale: keyof typeof dictionaries) {
  current = locale;
  document.documentElement.lang = locale;
}

export function t(key: string): string {
  const parts = key.split('.');
  let node: any = dictionaries[current];
  for (const p of parts) {
    node = node?.[p];
    if (node === undefined) return key;
  }
  return typeof node === 'string' ? node : key;
}
