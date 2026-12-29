import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import type { Task } from "../api/types";
import { makeDeal, mockApi, renderApp } from "../test/utils";
import { CompleteTaskDialog, NextStepCard, TaskRow } from "./tasks";

const step: Task = {
  id: 31,
  title: "Send revised proposal",
  due_date: "2026-12-30",
  status: "open",
  is_next_step: true,
  deal: { id: 7, title: "Shopfront lightbox" },
  contact: null,
  assignee: { id: 2, name: "Daniel Tan" },
  completed_at: null,
  overdue: false,
  due_today: true,
};

describe("CompleteTaskDialog", () => {
  it("completes a next step and schedules the one after it", async () => {
    const calls = mockApi({ "POST /tasks/31/complete": { task: step, next_step: null } });
    const onClose = vi.fn();
    renderApp(<CompleteTaskDialog task={step} onClose={onClose} />);
    expect(screen.getByText(/What's the next step for/)).toBeInTheDocument();
    const schedule = screen.getByRole("button", { name: "Done & schedule" });
    expect(schedule).toBeDisabled();
    await userEvent.type(screen.getByLabelText("Next step"), "Follow up on proposal");
    await userEvent.click(schedule);
    await waitFor(() => expect(onClose).toHaveBeenCalled());
    expect(calls[0]?.body).toEqual({
      next_step: { title: "Follow up on proposal", due_date: "2027-01-02" },
    });
    expect(calls[0]?.headers["X-CSRF-Token"]).toBe("test-token");
  });

  it("can finish without a next step", async () => {
    const calls = mockApi({ "POST /tasks/31/complete": { task: step, next_step: null } });
    const onClose = vi.fn();
    renderApp(<CompleteTaskDialog task={step} onClose={onClose} />);
    await userEvent.click(screen.getByRole("button", { name: "Done, no next step yet" }));
    await waitFor(() => expect(onClose).toHaveBeenCalled());
    expect(calls[0]?.body).toEqual({});
  });

  it("shows field errors from the API and stays open", async () => {
    mockApi({
      "POST /tasks/31/complete": () => ({
        status: 422,
        body: {
          error: {
            code: "validation_error",
            message: "Some fields need attention",
            details: [{ field: "next_step.due_date", message: "Can't be in the past" }],
          },
        },
      }),
    });
    const onClose = vi.fn();
    renderApp(<CompleteTaskDialog task={step} onClose={onClose} />);
    await userEvent.type(screen.getByLabelText("Next step"), "x");
    await userEvent.click(screen.getByRole("button", { name: "Done & schedule" }));
    expect(await screen.findByText("Can't be in the past")).toBeInTheDocument();
    expect(onClose).not.toHaveBeenCalled();
  });

  it("asks a simple question for plain tasks", () => {
    renderApp(
      <CompleteTaskDialog task={{ ...step, is_next_step: false, deal: null }} onClose={vi.fn()} />,
    );
    expect(screen.getByRole("button", { name: "Mark done" })).toBeEnabled();
    expect(screen.queryByLabelText("Next step")).not.toBeInTheDocument();
  });
});

describe("TaskRow", () => {
  it("opens the completion dialog from its checkbox", async () => {
    renderApp(
      <ul>
        <TaskRow task={{ ...step, overdue: true, due_today: false, due_date: "2026-12-28" }} />
      </ul>,
    );
    expect(screen.getByText("2 days ago")).toHaveClass("text-red-700");
    await userEvent.click(screen.getByRole("checkbox", { name: "Complete Send revised proposal" }));
    expect(screen.getByRole("dialog", { name: "Done: Send revised proposal" })).toBeInTheDocument();
  });
});

describe("NextStepCard", () => {
  it("warns when a deal has no next step and sets one", async () => {
    const calls = mockApi({ "POST /tasks": () => ({ status: 201, body: step }) });
    renderApp(<NextStepCard deal={makeDeal({ next_step: null })} />);
    expect(screen.getByText("This deal has no next step")).toBeInTheDocument();
    await userEvent.type(screen.getByLabelText("Next step"), "Call Farid");
    await userEvent.click(screen.getByRole("button", { name: "Set next step" }));
    await waitFor(() => expect(calls).toHaveLength(1));
    expect(calls[0]?.body).toEqual({
      title: "Call Farid",
      due_date: "2027-01-01",
      deal_id: 7,
      is_next_step: true,
    });
  });

  it("shows the next step and flags it when overdue", () => {
    renderApp(
      <NextStepCard
        deal={makeDeal({
          next_step: {
            id: 1,
            title: "Chase PO",
            due_date: "2026-12-29",
            assignee: { id: 2, name: "Daniel Tan" },
          },
        })}
      />,
    );
    expect(screen.getByText("Chase PO")).toBeInTheDocument();
    expect(screen.getByText(/Overdue · Yesterday/)).toBeInTheDocument();
  });

  it("is hidden for closed deals", () => {
    const { container } = renderApp(<NextStepCard deal={makeDeal({ status: "won" })} />);
    expect(container).toBeEmptyDOMElement();
  });
});
