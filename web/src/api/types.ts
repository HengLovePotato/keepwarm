// Mirrors the API's response models (see docs/openapi.yaml). Money is integer cents in the
// workspace currency; plain dates are "YYYY-MM-DD" in the workspace time zone.

export type Role = "owner" | "admin" | "member";
export type DealStatus = "open" | "won" | "lost";
export type LostReason = "price" | "timing" | "competitor" | "no_decision" | "no_fit" | "other";
export type Source = "manual" | "web_form" | "referral" | "outbound" | "event" | "other";
export type ActivityKind = "call" | "email" | "meeting" | "note" | "system";
export type Flag = "no_next_step" | "next_step_overdue" | "stale" | "close_date_passed";

export interface Ref {
  id: number;
  name: string;
}

export interface Page<T> {
  items: T[];
  total: number;
}

export interface Workspace {
  id: number;
  name: string;
  slug: string;
  timezone: string;
  currency: string;
  form_enabled: boolean;
  form_intro: string | null;
}

export interface User {
  id: number;
  name: string;
  email: string;
  role: Role;
  active: boolean;
  in_lead_rotation: boolean;
}

export interface Me {
  user: User;
  workspace: Workspace;
  today: string;
}

export interface Stage {
  id: number;
  name: string;
  position: number;
  probability: number;
  rot_days: number;
  open_count: number;
  deal_count: number;
}

export interface NextStep {
  id: number;
  title: string;
  due_date: string;
  assignee: Ref;
}

export interface Deal {
  id: number;
  title: string;
  value_cents: number;
  weighted_cents: number;
  status: DealStatus;
  stage: { id: number; name: string; probability: number; position: number };
  company: Ref | null;
  contact: Ref | null;
  owner: Ref;
  expected_close_date: string | null;
  source: Source;
  lost_reason: LostReason | null;
  lost_note: string | null;
  closed_at: string | null;
  stage_entered_at: string;
  last_activity_at: string;
  created_at: string;
  next_step: NextStep | null;
  attention: { flags: Flag[]; days_in_stage: number; days_since_activity: number };
}

export interface DealEvent {
  id: number;
  kind: "created" | "moved" | "won" | "lost" | "reopened";
  from_stage: string | null;
  to_stage: string | null;
  user: string | null;
  at: string;
}

export interface DealDetail extends Deal {
  events: DealEvent[];
}

export interface BoardColumn {
  stage: Stage;
  deals: Deal[];
  total_cents: number;
  weighted_cents: number;
}

export interface Board {
  columns: BoardColumn[];
  currency: string;
}

export interface Company {
  id: number;
  name: string;
  domain: string | null;
  phone: string | null;
  notes: string | null;
  owner: Ref | null;
  contact_count: number;
  open_deal_count: number;
  open_cents: number;
  created_at: string;
}

export interface Contact {
  id: number;
  first_name: string;
  last_name: string;
  full_name: string;
  email: string | null;
  phone: string | null;
  title: string | null;
  notes: string | null;
  company: Ref | null;
  owner: Ref | null;
  open_deal_count: number;
  created_at: string;
}

export interface Duplicate {
  first: Contact;
  second: Contact;
  reasons: ("same_phone" | "same_email" | "same_name")[];
}

export interface Activity {
  id: number;
  kind: ActivityKind;
  body: string;
  occurred_at: string;
  deal: { id: number; title: string } | null;
  contact: Ref | null;
  company: Ref | null;
  user: Ref | null;
}

export interface Task {
  id: number;
  title: string;
  due_date: string;
  status: "open" | "done" | "cancelled";
  is_next_step: boolean;
  deal: { id: number; title: string } | null;
  contact: Ref | null;
  assignee: Ref;
  completed_at: string | null;
  overdue: boolean;
  due_today: boolean;
}

export interface Invite {
  id: number;
  email: string;
  role: "admin" | "member";
  created_at: string;
  expires_at: string;
  accepted_at: string | null;
}

export interface Month {
  month: string;
  open_count: number;
  open_cents: number;
  weighted_cents: number;
  slipped_count: number;
  won_count: number;
  won_cents: number;
}

export interface Forecast {
  currency: string;
  months: Month[];
  unscheduled_count: number;
  unscheduled_cents: number;
  unscheduled_weighted_cents: number;
  by_owner: { owner: Ref; open_cents: number; weighted_cents: number; won_cents: number }[];
}

export interface Performance {
  currency: string;
  days: number;
  since: string;
  won_count: number;
  lost_count: number;
  win_rate: number | null;
  won_cents: number;
  average_won_cents: number | null;
  average_cycle_days: number | null;
  lost_reasons: Record<string, number>;
  funnel: { stage: Ref; reached: number; conversion_to_next: number | null }[];
  by_owner: {
    owner: Ref;
    won_count: number;
    lost_count: number;
    win_rate: number | null;
    won_cents: number;
  }[];
}

export interface Dashboard {
  today: string;
  currency: string;
  my_overdue: Task[];
  my_today: Task[];
  needs_attention: Deal[];
  open_count: number;
  open_cents: number;
  weighted_this_month_cents: number;
  won_this_month_cents: number;
}

export interface NextStepInput {
  title: string;
  due_date: string;
  assignee_id?: number | null;
}

export interface InviteCreatedOut {
  invite: Invite;
  token: string;
  join_path: string;
}
