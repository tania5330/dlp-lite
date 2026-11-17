import { createContext, useCallback, useContext, useState, ReactNode } from 'react';

type ToastKind = 'success' | 'error' | 'info' | 'warning';
interface Toast { id: string; kind: ToastKind; title: string; description?: string; }

interface ToastCtx {
  success: (title: string, description?: string) => void;
  error: (title: string, description?: string) => void;
}

const Ctx = createContext<ToastCtx | null>(null);

export function ToastProvider({ children }: { children: ReactNode }) {
  const [items, setItems] = useState<Toast[]>([]);
  const push = useCallback((t: Omit<Toast, 'id'>) => {
    const id = crypto.randomUUID();
    setItems((prev) => [...prev, { ...t, id }]);
    setTimeout(() => setItems((prev) => prev.filter((x) => x.id !== id)), 5000);
  }, []);
  const success = useCallback((t: string, d?: string) => push({ kind: 'success', title: t, description: d }), [push]);
  const error = useCallback((t: string, d?: string) => push({ kind: 'error', title: t, description: d }), [push]);

  return (
    <Ctx.Provider value={{ success, error }}>
      {children}
      <div className="fixed bottom-4 right-4 z-50 flex flex-col gap-2">
        {items.map((t) => (
          <div key={t.id} role="status" aria-live="polite"
            className={`rounded-lg shadow-lg px-4 py-3 text-sm border-l-4 bg-white ${
              t.kind === 'error' ? 'border-red-500' :
              t.kind === 'success' ? 'border-green-500' :
              t.kind === 'warning' ? 'border-yellow-500' : 'border-blue-500'
            }`}>
            <p className="font-semibold">{t.title}</p>
            {t.description && <p className="text-gray-500">{t.description}</p>}
          </div>
        ))}
      </div>
    </Ctx.Provider>
  );
}

export function useToast() {
  const ctx = useContext(Ctx);
  if (!ctx) throw new Error('useToast requiere ToastProvider');
  return ctx;
}
