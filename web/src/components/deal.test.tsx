import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import type { Stage } from "../api/types";
import { makeDeal, renderApp } from "../test/utils";
import { AttentionBadges, DealCard, Heat, StageStepper } from "./deal";

const stages: Stage[] = ["Lead", "Qualified", "Proposal", "Negotiation"].map((name, i) => ({
  id: i + 1,
  name,
  position: i,
  probability: [10, 25, 50, 75][i] ?? 0,
  rot_days: 7,
  open_count: 0,
  deal_count: 0,
}));

describe("AttentionBadges", () => {
  it("names each warning and shows how long a deal has been quiet", () => {
    const deal = makeDeal({
      attention: {
        flags: ["no_next_step", "stale", "close_date_passed"],
        days_in_stage: 12,
        days_since_activity: 12,
      },
    });
    renderApp(<AttentionBadges deal={deal} />);
    expect(screen.getByText("No next step")).toBeInTheDocument();
    expect(screen.getByText("Going cold · 12d")).toBeInTheDocument();
    expect(screen.getByText("Close date passed")).toBeInTheDocument();
  });

  it("stays quiet for closed deals", () => {
    const deal = makeDeal({
      status: "won",
      attention: { flags: ["stale"], days_in_stage: 1, days_since_activity: 30 },
    });
    const { container } = renderApp(<AttentionBadges deal={deal} />);
    expect(container).toBeEmptyDOMElement();
  });
});

describe("Heat", () => {
  it.each([
    [[], "Warm"],
    [["stale"], "Cooling"],
    [["next_step_overdue", "stale"], "Cold"],
  ] as const)("flags %j read as %s", (flags, label) => {
    renderApp(
      <Heat
        deal={makeDeal({
          attention: { flags: [...flags], days_in_stage: 1, days_since_activity: 1 },
        })}
      />,
    );
    expect(screen.getByText(label)).toBeInTheDocument();
  });
});

describe("DealCard", () => {
  it("shows value, next step and links to the deal", () => {
    renderApp(<DealCard deal={makeDeal()} />);
    expect(screen.getByRole("link", { name: "Shopfront lightbox" })).toHaveAttribute(
      "href",
      "/deals/7",
    );
    expect(screen.getByText(/MYR\s8,400/)).toBeInTheDocument();
    expect(screen.getByText("→ Send revised proposal · Today")).toBeInTheDocument();
  });

  it("highlights an overdue next step", () => {
    const deal = makeDeal({
      next_step: {
        id: 1,
        title: "Chase PO",
        due_date: "2026-12-25",
        assignee: { id: 2, name: "Daniel Tan" },
      },
    });
    renderApp(<DealCard deal={deal} />);
    expect(screen.getByText("→ Chase PO · 5 days ago")).toHaveClass("text-red-700");
  });

  it("moves the deal from its stage menu", async () => {
    const onMove = vi.fn();
    renderApp(<DealCard deal={makeDeal()} stages={stages} onMove={onMove} />);
    await userEvent.selectOptions(
      screen.getByLabelText("Move Shopfront lightbox to stage"),
      "Negotiation",
    );
    expect(onMove).toHaveBeenCalledWith(4);
  });
});

describe("StageStepper", () => {
  it("marks the current stage and moves on click", async () => {
    const onMove = vi.fn();
    renderApp(<StageStepper stages={stages} deal={makeDeal()} onMove={onMove} />);
    const current = screen.getByRole("button", { name: /Proposal/ });
    expect(current).toHaveAttribute("aria-current", "step");
    expect(current).toBeDisabled();
    await userEvent.click(screen.getByRole("button", { name: /Qualified/ }));
    expect(onMove).toHaveBeenCalledWith(2);
  });

  it("can't move a closed deal", () => {
    renderApp(
      <StageStepper stages={stages} deal={makeDeal({ status: "lost" })} onMove={vi.fn()} />,
    );
    for (const button of screen.getAllByRole("button")) expect(button).toBeDisabled();
  });
});
