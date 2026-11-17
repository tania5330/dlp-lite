import { Link } from 'react-router-dom';
import { ShieldAlert, Home } from 'lucide-react';

interface Props {
  code: string;
  title: string;
  description: string;
}

export function ErrorPage({ code, title, description }: Props) {
  return (
    <div className="flex min-h-[60vh] flex-col items-center justify-center text-center">
      <div className="flex h-16 w-16 items-center justify-center rounded-2xl bg-red-50 text-red-600 dark:bg-red-500/10 dark:text-red-400">
        <ShieldAlert className="h-8 w-8" />
      </div>
      <p className="mt-6 text-sm font-semibold uppercase tracking-widest text-slate-400">{code}</p>
      <h1 className="mt-1 text-2xl font-bold text-slate-900 dark:text-white">{title}</h1>
      <p className="mt-2 max-w-md text-sm text-slate-500 dark:text-slate-400">{description}</p>
      <Link to="/" className="btn-primary mt-6">
        <Home className="h-4 w-4" />
        Volver al panel
      </Link>
    </div>
  );
}

export function ForbiddenPage() {
  return (
    <ErrorPage
      code="403"
      title="Acceso denegado"
      description="Tu rol actual no cuenta con los permisos necesarios para ver este módulo."
    />
  );
}

export function NotFoundPage() {
  return (
    <ErrorPage
      code="404"
      title="Página no encontrada"
      description="La ruta solicitada no existe o fue movida."
    />
  );
}
