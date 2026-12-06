import { Navigate, type RouteObject } from "react-router";

import { APP_ROUTES } from "./apps";
import { RequireApp } from "./auth/RequireApp";
import { RequireAuth } from "./auth/RequireAuth";
import { RequireRole } from "./auth/RequireRole";
import { AppLayout } from "./layout/AppLayout";
import AuditLogPage from "./pages/admin/AuditLogPage";
import StoreDetailPage from "./pages/admin/StoreDetailPage";
import StoresPage from "./pages/admin/StoresPage";
import AcceptInvitePage from "./pages/auth/AcceptInvitePage";
import ForgotPasswordPage from "./pages/auth/ForgotPasswordPage";
import ResetPasswordPage from "./pages/auth/ResetPasswordPage";
import MatchesPage from "./pages/data/MatchesPage";
import ReadinessPage from "./pages/data/ReadinessPage";
import UploadHistoryPage from "./pages/data/UploadHistoryPage";
import UploadPage from "./pages/data/UploadPage";
import UploadReportPage from "./pages/data/UploadReportPage";
import HomePage from "./pages/HomePage";
import LoginPage from "./pages/LoginPage";
import NotFoundPage from "./pages/NotFoundPage";
import BranchesPage from "./pages/settings/BranchesPage";
import StoreSettingsPage from "./pages/settings/StoreSettingsPage";
import UserAccessPage from "./pages/settings/UserAccessPage";
import UsersPage from "./pages/settings/UsersPage";
import WebhookPage from "./pages/settings/WebhookPage";

export const routes: RouteObject[] = [
  { path: "/login", element: <LoginPage /> },
  { path: "/accept-invite", element: <AcceptInvitePage /> },
  { path: "/forgot-password", element: <ForgotPasswordPage /> },
  { path: "/reset-password", element: <ResetPasswordPage /> },
  {
    path: "/",
    element: (
      <RequireAuth>
        <AppLayout />
      </RequireAuth>
    ),
    children: [
      { index: true, element: <HomePage /> },
      {
        path: "admin",
        element: <RequireRole roles={["super_admin"]} />,
        children: [
          { index: true, element: <Navigate to="/admin/stores" replace /> },
          { path: "stores", element: <StoresPage /> },
          { path: "stores/:storeId", element: <StoreDetailPage /> },
          { path: "audit-log", element: <AuditLogPage /> },
        ],
      },
      {
        path: "settings",
        element: <RequireRole roles={["store_admin"]} />,
        children: [
          { index: true, element: <Navigate to="/settings/store" replace /> },
          { path: "store", element: <StoreSettingsPage /> },
          { path: "branches", element: <BranchesPage /> },
          { path: "users", element: <UsersPage /> },
          { path: "users/:userId/access", element: <UserAccessPage /> },
          { path: "webhook", element: <WebhookPage /> },
        ],
      },
      {
        path: "data",
        element: <RequireRole roles={["store_admin", "staff"]} />,
        children: [
          { index: true, element: <Navigate to="/data/uploads" replace /> },
          {
            path: "upload",
            element: (
              <RequireRole permission="can_upload">
                <UploadPage />
              </RequireRole>
            ),
          },
          { path: "uploads", element: <UploadHistoryPage /> },
          { path: "uploads/:uploadId", element: <UploadReportPage /> },
          { path: "readiness", element: <ReadinessPage /> },
          { path: "matches", element: <MatchesPage /> },
        ],
      },
      { element: <RequireApp />, children: APP_ROUTES },
      { path: "*", element: <NotFoundPage /> },
    ],
  },
];
