import { createBrowserRouter, Navigate } from 'react-router-dom';
import { AppLayout } from '@/components/layout/AppLayout';
import { ProtectedRoute } from './ProtectedRoute';
import { LoginPage } from '@/modules/auth/pages/LoginPage';
import { DashboardPage } from '@/modules/dashboard/pages/DashboardPage';
import { FindingsPage } from '@/modules/findings/pages/FindingsPage';
import { FilesPage } from '@/modules/files/pages/FilesPage';
import { RemediationPage } from '@/modules/remediation/pages/RemediationPage';
import { ReportsPage } from '@/modules/reports/pages/ReportsPage';
import { AuditPage } from '@/modules/audit/pages/AuditPage';
import { RepositoriesPage } from '@/modules/repositories/pages/RepositoriesPage';
import { UsersPage } from '@/modules/users/pages/UsersPage';
import { ForbiddenPage, NotFoundPage } from '@/modules/errors/pages/ErrorPage';

export const router = createBrowserRouter([
  { path: '/login', element: <LoginPage /> },
  { path: '/403', element: <ForbiddenPage /> },
  {
    element: <ProtectedRoute />,
    children: [
      {
        element: <AppLayout />,
        children: [
          { index: true, element: <DashboardPage /> },
          {
            element: <ProtectedRoute permission="finding:read" />,
            children: [{ path: 'findings', element: <FindingsPage /> }],
          },
          {
            element: <ProtectedRoute permission="file:read" />,
            children: [{ path: 'files', element: <FilesPage /> }],
          },
          {
            element: <ProtectedRoute permission="remediation:read" />,
            children: [{ path: 'remediation', element: <RemediationPage /> }],
          },
          {
            element: <ProtectedRoute permission="report:read" />,
            children: [{ path: 'reports', element: <ReportsPage /> }],
          },
          {
            element: <ProtectedRoute permission="audit:read" />,
            children: [{ path: 'audit', element: <AuditPage /> }],
          },
          {
            element: <ProtectedRoute permission="repository:read" />,
            children: [{ path: 'repositories', element: <RepositoriesPage /> }],
          },
          {
            element: <ProtectedRoute permission="user:read" />,
            children: [{ path: 'users', element: <UsersPage /> }],
          },
          { path: '*', element: <NotFoundPage /> },
        ],
      },
    ],
  },
  { path: '*', element: <Navigate to="/" replace /> },
]);
