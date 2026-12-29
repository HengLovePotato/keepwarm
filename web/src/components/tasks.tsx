import { useState, type FormEvent } from "react";
import { Link } from "react-router";

import { ApiError, api } from "../api/client";
import { useAction } from "../api/hooks";
import type { Deal, NextStepInput, Task } from "../api/types";
import { addDays, relativeDay } from "../lib/format";
import { useSession } from "../lib/session";
import { Button, ErrorBanner, Field, inputClass, Modal } from "./ui";

/** Title + due date inputs for a next step, used wherever one is scheduled. */
export function NextStepFields({
  value,
  onChange,
  errors = {},
  prefix = "next_step",
}: {
  value: NextStepInput;
  onChange: (next: NextStepInput) => void;
  errors?: Record<string, string>;
  prefix?: string;
}) {
  const { today } = useSession();
  const key = (name: string) => (prefix ? `${prefix}.${name}` : name);
  return (
    <div className="grid gap-3 sm:grid-cols-[1fr_11rem]">
      <Field label="Next step" error={errors[key("title")]}>
        {(id, describedBy) => (
          <input
            id={id}
            aria-describedby={describedBy}
            className={inputClass}
            placeholder="e.g. Send the revised quote"
            value={value.title}
            onChange={(event) => onChange({ ...value, title: event.target.value })}
          />
        )}
      </Field>
      <Field label="Due" error={errors[key("due_date")]}>
        {(id, describedBy) => (
          <input
            id={id}
            type="date"
            min={today}
            aria-describedby={describedBy}
            className={inputClass}
            value={value.due_date}
            onChange={(event) => onChange({ ...value, due_date: event.target.value })}
          />
        )}
      </Field>
    </div>
  );
}

/**
 * Completing a deal's next step asks for the one after it, because a deal without a plan is
 * how deals go cold. Skipping is allowed but leaves the deal flagged "No next step".
 */
export function CompleteTaskDialog({ task, onClose }: { task: Task; onClose: () => void }) {
  const { today } = useSession();
  const asksForNext = task.is_next_step && task.deal !== null;
  const [next, setNext] = useState<NextStepInput>({ title: "", due_date: addDays(today, 3) });
  const complete = useAction((body: { next_step?: NextStepInput }) =>
    api.post(`/tasks/${task.id}/complete`, body),
  );
  const fieldErrors = complete.error instanceof ApiError ? complete.error.fieldErrors : {};

  async function submit(event: FormEvent, withNext: boolean) {
    event.preventDefault();
    await complete.mutateAsync(withNext ? { next_step: next } : {});
    onClose();
  }

  return (
    <Modal title={`Done: ${task.title}`} onClose={onClose}>
      <form onSubmit={(event) => submit(event, asksForNext)} className="flex flex-col gap-4">
        {asksForNext ? (
          <>
            <p className="text-sm text-stone-600">
              What&apos;s the next step for <strong>{task.deal?.title}</strong>?
            </p>
            <NextStepFields value={next} onChange={setNext} errors={fieldErrors} />
          </>
        ) : (
          <p className="text-sm text-stone-600">Mark this task as done?</p>
        )}
        <ErrorBanner error={complete.error} />
        <div className="flex flex-wrap justify-end gap-2">
          {asksForNext ? (
            <Button
              variant="ghost"
              onClick={(event) => submit(event, false)}
              disabled={complete.isPending}
            >
              Done, no next step yet
            </Button>
          ) : null}
          <Button
            type="submit"
            busy={complete.isPending}
            disabled={asksForNext && !next.title.trim()}
          >
            {asksForNext ? "Done & schedule" : "Mark done"}
          </Button>
        </div>
      </form>
    </Modal>
  );
}

export function TaskRow({ task, showDeal = true }: { task: Task; showDeal?: boolean }) {
  const { today } = useSession();
  const [completing, setCompleting] = useState(false);
  const reopen = useAction(() => api.post(`/tasks/${task.id}/reopen`));
  const done = task.status !== "open";
  return (
    <li className="flex items-start gap-3 py-2.5">
      <input
        type="checkbox"
        className="mt-0.5 h-4 w-4 shrink-0 accent-ember-700"
        checked={done}
        aria-label={done ? `Reopen ${task.title}` : `Complete ${task.title}`}
        onChange={() => (done ? reopen.mutate(undefined) : setCompleting(true))}
        disabled={task.status === "cancelled"}
      />
      <div className="min-w-0 flex-1">
        <p className={`text-sm ${done ? "text-stone-400 line-through" : "text-stone-900"}`}>
          {task.title}
          {task.is_next_step && !done ? (
            <span className="ml-2 inline-block rounded bg-ember-50 px-1.5 py-0.5 whitespace-nowrap text-[0.65rem] font-semibold tracking-wide text-ember-800 uppercase">
              Next step
            </span>
          ) : null}
        </p>
        <p className="mt-0.5 flex flex-wrap gap-x-2 text-xs text-stone-500">
          <span
            className={
              task.overdue
                ? "font-medium text-red-700"
                : task.due_today
                  ? "font-medium text-ember-800"
                  : ""
            }
          >
            {task.status === "cancelled" ? "Cancelled" : relativeDay(task.due_date, today)}
          </span>
          {showDeal && task.deal ? (
            <Link className="hover:text-ember-800" to={`/deals/${task.deal.id}`}>
              {task.deal.title}
            </Link>
          ) : null}
          {task.contact && !task.deal ? (
            <Link className="hover:text-ember-800" to={`/contacts/${task.contact.id}`}>
              {task.contact.name}
            </Link>
          ) : null}
          <span>{task.assignee.name}</span>
        </p>
      </div>
      {completing ? <CompleteTaskDialog task={task} onClose={() => setCompleting(false)} /> : null}
    </li>
  );
}

/** The deal page's "what happens next" panel. */
export function NextStepCard({ deal }: { deal: Deal }) {
  const { today } = useSession();
  const [completing, setCompleting] = useState(false);
  const [draft, setDraft] = useState<NextStepInput>({ title: "", due_date: addDays(today, 2) });
  const add = useAction((step: NextStepInput) =>
    api.post("/tasks", { ...step, deal_id: deal.id, is_next_step: true }),
  );
  const fieldErrors = add.error instanceof ApiError ? add.error.fieldErrors : {};

  if (deal.status !== "open") return null;
  const step = deal.next_step;
  if (step) {
    const overdue = step.due_date < today;
    const task: Task = {
      id: step.id,
      title: step.title,
      due_date: step.due_date,
      status: "open",
      is_next_step: true,
      deal: { id: deal.id, title: deal.title },
      contact: deal.contact,
      assignee: step.assignee,
      completed_at: null,
      overdue,
      due_today: step.due_date === today,
    };
    return (
      <section
        aria-label="What happens next"
        className={`rounded-xl p-4 ring-1 ${overdue ? "bg-red-50 ring-red-200" : "bg-ember-50 ring-ember-200"}`}
      >
        <p className="text-xs font-semibold tracking-wide text-stone-500 uppercase">Next step</p>
        <div className="mt-1 flex flex-wrap items-center justify-between gap-3">
          <div>
            <p className="font-medium text-stone-900">{step.title}</p>
            <p className={`text-sm ${overdue ? "font-medium text-red-700" : "text-stone-600"}`}>
              {overdue ? "Overdue · " : ""}
              {relativeDay(step.due_date, today)} · {step.assignee.name}
            </p>
          </div>
          <Button onClick={() => setCompleting(true)}>Done…</Button>
        </div>
        {completing ? (
          <CompleteTaskDialog task={task} onClose={() => setCompleting(false)} />
        ) : null}
      </section>
    );
  }
  return (
    <section
      aria-label="What happens next"
      className="rounded-xl bg-red-50 p-4 ring-1 ring-red-200"
    >
      <p className="font-medium text-red-900">This deal has no next step</p>
      <p className="mb-3 text-sm text-red-800">
        Decide what happens next so it doesn&apos;t go cold.
      </p>
      <form
        className="flex flex-col gap-3"
        onSubmit={async (event) => {
          event.preventDefault();
          await add.mutateAsync(draft);
          setDraft({ title: "", due_date: addDays(today, 2) });
        }}
      >
        <NextStepFields value={draft} onChange={setDraft} errors={fieldErrors} prefix="" />
        <ErrorBanner error={add.error} />
        <div>
          <Button type="submit" busy={add.isPending} disabled={!draft.title.trim()}>
            Set next step
          </Button>
        </div>
      </form>
    </section>
  );
}
