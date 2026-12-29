import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render } from "@testing-library/react";
import type { ReactElement } from "react";
import { MemoryRouter, Route, Routes } from "react-router";
import { vi } from "vitest";

import type { Deal, Me } from "../api/types";
import { SessionContext } from "../lib/session";

export const me: Me = {
  user: {
    id: 2,
    name: "Daniel Tan",
    email: "daniel@brightline.example",
    role: "admin",
    active: true,
    in_lead_rotation: true,
  },
  workspace: {
    id: 1,
    name: "Brightline Signs & Print",
    slug: "brightline",
    timezone: "Asia/Kuala_Lumpur",
    currency: "MYR",
    form_enabled: true,
    form_intro: null,
  },
  today: "2026-12-30",
};

export function makeDeal(overrides: Partial<Deal> = {}): Deal {
  return {
    id: 7,
    title: "Shopfront lightbox",
    value_cents: 840_000,
    weighted_cents: 420_000,
    status: "open",
    stage: { id: 3, name: "Proposal", probability: 50, position: 2 },
    company: { id: 1, name: "Kopi Kita Cafe" },
    contact: { id: 1, name: "Farid Ismail" },
    owner: { id: 2, name: "Daniel Tan" },
    expected_close_date: "2027-01-13",
    source: "manual",
    lost_reason: null,
    lost_note: null,
    closed_at: null,
    stage_entered_at: "2026-12-26T00:00:00Z",
    last_activity_at: "2026-12-29T00:00:00Z",
    created_at: "2026-12-09T00:00:00Z",
    next_step: {
      id: 31,
      title: "Send revised proposal",
      due_date: "2026-12-30",
      assignee: { id: 2, name: "Daniel Tan" },
    },
    attention: { flags: [], days_in_stage: 4, days_since_activity: 1 },
    ...overrides,
  };
}

type Handler = (body: unknown, init: RequestInit) => { status?: number; body?: unknown };

/** Stub fetch with "METHOD /path" handlers; unmatched requests fail the test loudly. */
export function mockApi(handlers: Record<string, Handler | object>) {
  document.cookie = "kw_csrf=test-token";
  const calls: { method: string; path: string; body: unknown; headers: Record<string, string> }[] =
    [];
  const fetchMock = vi.fn(async (input: RequestInfo | URL, init: RequestInit = {}) => {
    const url = new URL(String(input), "http://localhost");
    const method = init.method ?? "GET";
    const path = url.pathname.replace("/api/v1", "") + url.search;
    const body = init.body ? JSON.parse(String(init.body)) : undefined;
    calls.push({ method, path, body, headers: (init.headers ?? {}) as Record<string, string> });
    const key = `${method} ${path}`;
    const handler = handlers[key] ?? handlers[`${method} ${url.pathname.replace("/api/v1", "")}`];
    if (!handler) throw new Error(`Unexpected request: ${key}`);
    const result =
      typeof handler === "function" ? (handler as Handler)(body, init) : { body: handler };
    const status = result.status ?? 200;
    return new Response(status === 204 ? null : JSON.stringify(result.body ?? {}), {
      status,
      headers: { "Content-Type": "application/json" },
    });
  });
  vi.stubGlobal("fetch", fetchMock);
  return calls;
}

export function renderApp(
  ui: ReactElement,
  {
    route = "/",
    path = "*",
    session = me,
  }: { route?: string; path?: string; session?: Me | null } = {},
) {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  });
  return render(
    <QueryClientProvider client={client}>
      <SessionContext.Provider value={session}>
        <MemoryRouter initialEntries={[route]}>
          <Routes>
            <Route path={path} element={ui} />
          </Routes>
        </MemoryRouter>
      </SessionContext.Provider>
    </QueryClientProvider>,
  );
}
