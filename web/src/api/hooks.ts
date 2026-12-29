import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api, query } from "./client";
import type {
  Activity,
  Board,
  Company,
  Contact,
  Dashboard,
  Deal,
  DealDetail,
  Duplicate,
  Forecast,
  Invite,
  Me,
  Page,
  Performance,
  Stage,
  Task,
  User,
  Workspace,
} from "./types";

export const useMe = () =>
  useQuery({ queryKey: ["me"], queryFn: () => api.get<Me>("/auth/me"), retry: false });

export const useDashboard = () =>
  useQuery({ queryKey: ["dashboard"], queryFn: () => api.get<Dashboard>("/dashboard") });

export const useBoard = (ownerId: number | null) =>
  useQuery({
    queryKey: ["pipeline", ownerId],
    queryFn: () => api.get<Board>(`/pipeline${query({ owner_id: ownerId })}`),
  });

export interface DealFilters {
  status?: string;
  q?: string;
  owner_id?: number | null;
  company_id?: number;
  contact_id?: number;
  limit?: number;
  offset?: number;
}

export const useDeals = (filters: DealFilters) =>
  useQuery({
    queryKey: ["deals", filters],
    queryFn: () => api.get<Page<Deal>>(`/deals${query({ ...filters })}`),
  });

export const useDeal = (id: number) =>
  useQuery({ queryKey: ["deal", id], queryFn: () => api.get<DealDetail>(`/deals/${id}`) });

export const useStages = () =>
  useQuery({ queryKey: ["stages"], queryFn: () => api.get<Stage[]>("/stages") });

export const useUsers = () =>
  useQuery({ queryKey: ["users"], queryFn: () => api.get<User[]>("/users") });

export const useWorkspace = () =>
  useQuery({ queryKey: ["workspace"], queryFn: () => api.get<Workspace>("/workspace") });

export const useInvites = (enabled: boolean) =>
  useQuery({ queryKey: ["invites"], queryFn: () => api.get<Invite[]>("/invites"), enabled });

export const useCompanies = (q: string, limit = 50) =>
  useQuery({
    queryKey: ["companies", q, limit],
    queryFn: () => api.get<Page<Company>>(`/companies${query({ q, limit })}`),
  });

export const useCompany = (id: number) =>
  useQuery({ queryKey: ["company", id], queryFn: () => api.get<Company>(`/companies/${id}`) });

export const useContacts = (params: { q?: string; company_id?: number; limit?: number }) =>
  useQuery({
    queryKey: ["contacts", params],
    queryFn: () => api.get<Page<Contact>>(`/contacts${query(params)}`),
  });

export const useContact = (id: number) =>
  useQuery({ queryKey: ["contact", id], queryFn: () => api.get<Contact>(`/contacts/${id}`) });

export const useDuplicates = () =>
  useQuery({
    queryKey: ["duplicates"],
    queryFn: () => api.get<Duplicate[]>("/contacts/duplicates"),
  });

export const useActivities = (params: {
  deal_id?: number;
  contact_id?: number;
  company_id?: number;
}) =>
  useQuery({
    queryKey: ["activities", params],
    queryFn: () => api.get<Activity[]>(`/activities${query(params)}`),
  });

export const useTasks = (params: {
  scope?: "mine" | "all";
  status?: string;
  deal_id?: number;
  contact_id?: number;
}) =>
  useQuery({
    queryKey: ["tasks", params],
    queryFn: () => api.get<Task[]>(`/tasks${query(params)}`),
  });

export const useForecast = (months: number) =>
  useQuery({
    queryKey: ["forecast", months],
    queryFn: () => api.get<Forecast>(`/reports/forecast${query({ months })}`),
  });

export const usePerformance = (days: number) =>
  useQuery({
    queryKey: ["performance", days],
    queryFn: () => api.get<Performance>(`/reports/performance${query({ days })}`),
  });

/**
 * A mutation that refreshes every cached view when it succeeds. CRM screens overlap heavily
 * (a completed task changes the deal, the dashboard and the board), so a blanket refresh keeps
 * them honest without hand-maintained cache keys.
 */
export function useAction<TInput, TResult>(fn: (input: TInput) => Promise<TResult>) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: fn,
    onSuccess: async () => {
      await client.invalidateQueries();
    },
  });
}
