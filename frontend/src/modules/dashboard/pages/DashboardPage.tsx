import { ReactNode } from 'react';
import { useQuery } from '@tanstack/react-query';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import {
  AlertTriangle,
  Clock,
  FileSearch,
  FolderLock,
  ScanLine,
  ShieldAlert,
} from 'lucide-react';
import { dashboardApi } from '@/api/dashboard.api';
import { PageHeader } from '@/components/ui/PageHeader';
import { StatCard } from '@/components/ui/StatCard';
import { CATEGORY_HEX, CATEGORY_LABEL, SEVERITY_HEX, SEVERITY_LABEL } from '@/lib/severity';

function ChartCard({ title, subtitle, children }: { title: string; subtitle?: string; children: ReactNode }) {
  return (
    <div className="card p-5">
      <div className="mb-4">
        <h3 className="text-sm font-semibold text-slate-800 dark:text-slate-100">{title}</h3>
        {subtitle && <p className="text-xs text-slate-500 dark:text-slate-400">{subtitle}</p>}
      </div>
      <div className="h-64 w-full">{children}</div>
    </div>
  );
}

const tooltipStyle = {
  borderRadius: 12,
  border: '1px solid #e2e8f0',
  fontSize: 12,
  boxShadow: '0 8px 24px -6px rgb(15 23 42 / 0.18)',
  background: '#ffffff',
  color: '#0f172a',
};

const axisProps = { stroke: '#94a3b8', fontSize: 11, tickLine: false } as const;

export function DashboardPage() {
  const { data, isLoading } = useQuery({ queryKey: ['dashboard'], queryFn: dashboardApi.summary });

  if (isLoading) {
    return <div className="card p-10 text-center text-sm text-slate-500">Cargando indicadores…</div>;
  }
  if (!data) {
    return <div className="card p-10 text-center text-sm text-slate-500">Sin datos disponibles</div>;
  }

  const severityData = Object.entries(data.by_severity ?? {}).map(([key, value]) => ({
    name: SEVERITY_LABEL[key] ?? key,
    key,
    value,
  }));

  const categoryData = Object.entries(data.by_category ?? {}).map(([key, value]) => ({
    name: CATEGORY_LABEL[key] ?? key,
    key,
    value,
  }));

  const typeData = Object.entries(data.by_type ?? {})
    .map(([key, value]) => ({ name: key, value }))
    .sort((a, b) => b.value - a.value)
    .slice(0, 8);

  const locationData = Object.entries(data.by_location ?? {})
    .map(([name, value]) => ({ name, value }))
    .sort((a, b) => b.value - a.value)
    .slice(0, 6);

  const trendData = (data.trends ?? []).map((t) => ({
    date: t.date.slice(5),
    hallazgos: t.count,
  }));

  return (
    <div className="space-y-6">
      <PageHeader
        title="Panel de control DLP"
        subtitle="Indicadores en tiempo real de hallazgos, cuarentena y tendencias de fuga de información."
      />

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3 2xl:grid-cols-6">
        <StatCard
          label="Archivos escaneados"
          value={data.total_files.toLocaleString('es-ES')}
          icon={<ScanLine className="h-5 w-5" />}
          tone="brand"
          hint={`${data.quarantined_files} en cuarentena`}
        />
        <StatCard
          label="Hallazgos totales"
          value={data.total_findings.toLocaleString('es-ES')}
          icon={<FileSearch className="h-5 w-5" />}
          tone="purple"
          hint={`${data.dismissed_findings} descartados`}
        />
        <StatCard
          label="Hallazgos abiertos"
          value={data.open_findings.toLocaleString('es-ES')}
          icon={<AlertTriangle className="h-5 w-5" />}
          tone="amber"
        />
        <StatCard
          label="Críticos"
          value={(data.by_severity?.critical ?? 0).toLocaleString('es-ES')}
          icon={<ShieldAlert className="h-5 w-5" />}
          tone="red"
        />
        <StatCard
          label="En cuarentena"
          value={data.quarantined_findings.toLocaleString('es-ES')}
          icon={<FolderLock className="h-5 w-5" />}
          tone="purple"
        />
        <StatCard
          label="MTTR"
          value={data.mttr_hours != null ? `${data.mttr_hours} h` : '—'}
          icon={<Clock className="h-5 w-5" />}
          tone="emerald"
          hint="Tiempo medio de remediación"
        />
      </div>

      <div className="grid gap-5 xl:grid-cols-3">
        <div className="xl:col-span-2">
          <ChartCard title="Tendencia de hallazgos" subtitle="Últimos 14 días">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={trendData} margin={{ top: 5, right: 12, left: -18, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                <XAxis dataKey="date" {...axisProps} />
                <YAxis allowDecimals={false} {...axisProps} />
                <Tooltip contentStyle={tooltipStyle} />
                <Line
                  type="monotone"
                  dataKey="hallazgos"
                  stroke="#2563eb"
                  strokeWidth={2.5}
                  dot={{ r: 3, fill: '#2563eb' }}
                  activeDot={{ r: 5 }}
                />
              </LineChart>
            </ResponsiveContainer>
          </ChartCard>
        </div>

        <ChartCard title="Hallazgos por categoría" subtitle="Distribución por naturaleza del dato">
          <ResponsiveContainer width="100%" height="100%">
            <PieChart>
              <Pie
                data={categoryData}
                dataKey="value"
                nameKey="name"
                innerRadius={48}
                outerRadius={80}
                paddingAngle={3}
              >
                {categoryData.map((entry) => (
                  <Cell key={entry.key} fill={CATEGORY_HEX[entry.key] ?? '#64748b'} />
                ))}
              </Pie>
              <Legend verticalAlign="bottom" height={28} iconType="circle" wrapperStyle={{ fontSize: 12 }} />
              <Tooltip contentStyle={tooltipStyle} />
            </PieChart>
          </ResponsiveContainer>
        </ChartCard>

        <ChartCard title="Severidad" subtitle="Hallazgos por nivel de riesgo">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={severityData} margin={{ top: 5, right: 12, left: -18, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
              <XAxis dataKey="name" {...axisProps} />
              <YAxis allowDecimals={false} {...axisProps} />
              <Tooltip contentStyle={tooltipStyle} />
              <Bar dataKey="value" radius={[6, 6, 0, 0]}>
                {severityData.map((entry) => (
                  <Cell key={entry.key} fill={SEVERITY_HEX[entry.key] ?? '#64748b'} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </ChartCard>

        <ChartCard title="Tipos de dato más frecuentes" subtitle="Top 8 patrones detectados">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={typeData} layout="vertical" margin={{ top: 5, right: 16, left: 30, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" horizontal={false} />
              <XAxis type="number" allowDecimals={false} {...axisProps} />
              <YAxis type="category" dataKey="name" width={110} {...axisProps} />
              <Tooltip contentStyle={tooltipStyle} />
              <Bar dataKey="value" fill="#7c3aed" radius={[0, 6, 6, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </ChartCard>

        <ChartCard title="Ubicaciones con más hallazgos" subtitle="Carpetas de mayor riesgo">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={locationData} layout="vertical" margin={{ top: 5, right: 16, left: 10, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" horizontal={false} />
              <XAxis type="number" allowDecimals={false} {...axisProps} />
              <YAxis type="category" dataKey="name" width={130} {...axisProps} />
              <Tooltip contentStyle={tooltipStyle} />
              <Bar dataKey="value" fill="#0ea5e9" radius={[0, 6, 6, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </ChartCard>
      </div>
    </div>
  );
}
