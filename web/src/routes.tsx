import { createBrowserRouter } from "react-router";

import { Layout } from "./components/Layout";
import { RequireSession } from "./components/RequireSession";
import { CompaniesPage, CompanyPage } from "./pages/Companies";
import { ContactPage, ContactsPage, DuplicatesPage } from "./pages/Contacts";
import { DashboardPage } from "./pages/Dashboard";
import { DealPage } from "./pages/DealDetail";
import { DealsPage, NewDealPage } from "./pages/Deals";
import { JoinPage, LoginPage, RegisterPage } from "./pages/Auth";
import { NotFoundPage } from "./pages/NotFound";
import { PipelinePage } from "./pages/Pipeline";
import { PublicFormPage } from "./pages/PublicForm";
import { ReportsPage } from "./pages/Reports";
import { SettingsPage } from "./pages/Settings";
import { TasksPage } from "./pages/Tasks";

export const routes = [
  { path: "/login", element: <LoginPage /> },
  { path: "/register", element: <RegisterPage /> },
  { path: "/join/:token", element: <JoinPage /> },
  { path: "/f/:slug", element: <PublicFormPage /> },
  {
    element: <RequireSession />,
    children: [
      {
        element: <Layout />,
        children: [
          { index: true, element: <DashboardPage /> },
          { path: "pipeline", element: <PipelinePage /> },
          { path: "deals", element: <DealsPage /> },
          { path: "deals/new", element: <NewDealPage /> },
          { path: "deals/:id", element: <DealPage /> },
          { path: "tasks", element: <TasksPage /> },
          { path: "contacts", element: <ContactsPage /> },
          { path: "contacts/duplicates", element: <DuplicatesPage /> },
          { path: "contacts/:id", element: <ContactPage /> },
          { path: "companies", element: <CompaniesPage /> },
          { path: "companies/:id", element: <CompanyPage /> },
          { path: "reports", element: <ReportsPage /> },
          { path: "settings", element: <SettingsPage /> },
          { path: "*", element: <NotFoundPage /> },
        ],
      },
    ],
  },
];

export const createRouter = () => createBrowserRouter(routes);
