import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import type { Board, Dashboard, Stage } from "../api/types";
import { makeDeal, me, mockApi, renderApp } from "../test/utils";
import { LoginPage } from "./Auth";
import { DashboardPage } from "./Dashboard";
import { NewDealPage } from "./Deals";
import { PipelinePage } from "./Pipeline";
import { PublicFormPage } from "./PublicForm";

const stages: Stage[] = [
  { id: 1, name: "Lead", position: 0, probability: 10, rot_days: 14, open_count: 1, deal_count: 1 },
  {
    id: 3,
    name: "Proposal",
    position: 1,
    probability: 50,
    rot_days: 7,
    open_count: 1,
    deal_count: 1,
  },
];

describe("LoginPage", () => {
  it("shows the server's message when sign-in fails", async () => {
    mockApi({
      "POST /auth/login": () => ({
        status: 401,
        body: { error: { code: "bad_credentials", message: "Email or password is incorrect" } },
      }),
    });
    renderApp(<LoginPage />, { session: null });
    await userEvent.type(screen.getByLabelText("Email"), "aisha@brightline.example");
    await userEvent.type(screen.getByLabelText("Password"), "wrong-password");
    await userEvent.click(screen.getByRole("button", { name: "Sign in" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Email or password is incorrect");
  });

  it("signs in with the typed credentials", async () => {
    const calls = mockApi({ "POST /auth/login": me });
    renderApp(<LoginPage />, { session: null });
    await userEvent.type(screen.getByLabelText("Email"), "daniel@brightline.example");
    await userEvent.type(screen.getByLabelText("Password"), "keepwarm-demo");
    await userEvent.click(screen.getByRole("button", { name: "Sign in" }));
    await waitFor(() => expect(calls).toHaveLength(1));
    expect(calls[0]?.body).toEqual({
      email: "daniel@brightline.example",
      password: "keepwarm-demo",
    });
  });
});

describe("DashboardPage", () => {
  it("shows today's tasks, numbers and deals needing attention", async () => {
    const dashboard: Dashboard = {
      today: "2026-12-30",
      currency: "MYR",
      my_overdue: [
        {
          id: 1,
          title: "Call Dr. Priya",
          due_date: "2026-12-28",
          status: "open",
          is_next_step: true,
          deal: { id: 2, title: "Clinic wayfinding" },
          contact: null,
          assignee: { id: 2, name: "Daniel Tan" },
          completed_at: null,
          overdue: true,
          due_today: false,
        },
      ],
      my_today: [],
      needs_attention: [
        makeDeal({
          title: "Warehouse signage",
          next_step: null,
          attention: { flags: ["no_next_step"], days_in_stage: 3, days_since_activity: 3 },
        }),
      ],
      open_count: 14,
      open_cents: 245_200_00,
      weighted_this_month_cents: 14_000_00,
      won_this_month_cents: 24_500_00,
    };
    mockApi({ "GET /dashboard": dashboard });
    renderApp(<DashboardPage />);
    expect(await screen.findByText("Today, Wednesday 30 Dec")).toBeInTheDocument();
    expect(screen.getByText("Overdue (1)")).toBeInTheDocument();
    expect(screen.getByText("Call Dr. Priya")).toBeInTheDocument();
    expect(screen.getByText("14")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /Warehouse signage/ })).toHaveAttribute(
      "href",
      "/deals/7",
    );
    expect(screen.getByText("No next step")).toBeInTheDocument();
  });
});

describe("PipelinePage", () => {
  it("lays out stages with totals and moves a deal from its menu", async () => {
    const board: Board = {
      currency: "MYR",
      columns: [
        { stage: stages[0]!, deals: [], total_cents: 0, weighted_cents: 0 },
        {
          stage: stages[1]!,
          deals: [makeDeal()],
          total_cents: 8_400_00,
          weighted_cents: 4_200_00,
        },
      ],
    };
    const calls = mockApi({
      "GET /pipeline": board,
      "GET /users": [me.user],
      "POST /deals/7/move": makeDeal({
        stage: { id: 1, name: "Lead", probability: 10, position: 0 },
      }),
    });
    renderApp(<PipelinePage />);
    const proposal = await screen.findByRole("region", { name: "Proposal" });
    expect(within(proposal).getByText(/1 deal ·/)).toBeInTheDocument();
    expect(
      within(screen.getByRole("region", { name: "Lead" })).getByText("No deals here"),
    ).toBeInTheDocument();
    await userEvent.selectOptions(
      screen.getByLabelText("Move Shopfront lightbox to stage"),
      "Lead",
    );
    await waitFor(() => expect(calls.some((c) => c.method === "POST")).toBe(true));
    expect(calls.find((c) => c.method === "POST")?.body).toEqual({ stage_id: 1 });
  });
});

describe("NewDealPage", () => {
  it("validates the amount, then creates the deal with its first next step", async () => {
    const calls = mockApi({
      "GET /stages": stages,
      "GET /users": [me.user],
      "POST /deals": () => ({ status: 201, body: makeDeal({ id: 99 }) }),
    });
    renderApp(<NewDealPage />);
    await userEvent.type(screen.getByLabelText("Deal name"), "Menu boards");
    await userEvent.type(screen.getByLabelText("Value (MYR)"), "12.345");
    await userEvent.click(screen.getByRole("button", { name: "Create deal" }));
    expect(screen.getByText("Enter an amount like 1250 or 1,250.50")).toBeInTheDocument();
    expect(calls.filter((c) => c.method === "POST")).toHaveLength(0);
    await userEvent.clear(screen.getByLabelText("Value (MYR)"));
    await userEvent.type(screen.getByLabelText("Value (MYR)"), "4,200");
    await userEvent.type(screen.getByLabelText("Next step"), "Send mock-ups");
    await userEvent.click(screen.getByRole("button", { name: "Create deal" }));
    await waitFor(() => expect(calls.some((c) => c.method === "POST")).toBe(true));
    expect(calls.find((c) => c.method === "POST")?.body).toEqual({
      title: "Menu boards",
      value_cents: 420_000,
      owner_id: 2,
      contact_id: null,
      company_id: null,
      expected_close_date: null,
      source: "manual",
      next_step: { title: "Send mock-ups", due_date: "2027-01-01" },
    });
  });
});

describe("PublicFormPage", () => {
  it("sends an enquiry without signing in and thanks the visitor", async () => {
    const calls = mockApi({
      "GET /public/forms/brightline": {
        workspace_name: "Brightline Signs & Print",
        intro: "Tell us about your job",
      },
      "POST /public/forms/brightline/leads": () => ({ status: 202, body: { received: true } }),
    });
    renderApp(<PublicFormPage />, { route: "/f/brightline", path: "/f/:slug", session: null });
    expect(
      await screen.findByRole("heading", { name: "Brightline Signs & Print" }),
    ).toBeInTheDocument();
    await userEvent.type(screen.getByLabelText("Your name"), "Lisa Simpson");
    await userEvent.type(screen.getByLabelText("Email"), "lisa@springfield.example");
    await userEvent.type(screen.getByLabelText("How can we help?"), "30 banners please");
    await userEvent.click(screen.getByRole("button", { name: "Send enquiry" }));
    expect(await screen.findByText("Thanks, we've got your message.")).toBeInTheDocument();
    expect(calls.at(-1)?.body).toMatchObject({
      name: "Lisa Simpson",
      email: "lisa@springfield.example",
      message: "30 banners please",
      website: null,
    });
  });

  it("explains when the form is switched off", async () => {
    mockApi({
      "GET /public/forms/closed": () => ({
        status: 404,
        body: { error: { code: "not_found", message: "Form not found" } },
      }),
    });
    renderApp(<PublicFormPage />, { route: "/f/closed", path: "/f/:slug", session: null });
    expect(await screen.findByText("This form isn't available")).toBeInTheDocument();
  });
});
