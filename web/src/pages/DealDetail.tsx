import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router";

import { ApiError, api } from "../api/client";
import { useAction, useActivities, useDeal, useStages, useTasks } from "../api/hooks";
import type { DealDetail, LostReason, NextStepInput } from "../api/types";
import { ActivityComposer, Timeline } from "../components/activity";
import { AttentionBadges, StageStepper, StatusBadge } from "../components/deal";
import { DealForm } from "../components/forms";
import { NextStepCard, NextStepFields, TaskRow } from "../components/tasks";
import {
  Button,
  Card,
  ErrorBanner,
  Field,
  inputClass,
  Loading,
  Modal,
  PageHeader,
} from "../components/ui";
import {
  addDays,
  formatDateTime,
  formatDay,
  formatMoney,
  labelFor,
  LOST_REASONS,
  SOURCES,
} from "../lib/format";
import { isAdmin, useSession } from "../lib/session";

function LoseDialog({ deal, onClose }: { deal: DealDetail; onClose: () => void }) {
  const [reason, setReason] = useState<LostReason>("price");
  const [note, setNote] = useState("");
  const lose = useAction(() => api.post(`/deals/${deal.id}/lose`, { reason, note: note || null }));
  return (
    <Modal title="Mark as lost" onClose={onClose}>
      <form
        className="flex flex-col gap-4"
        onSubmit={async (event) => {
          event.preventDefault();
          await lose.mutateAsync(undefined);
          onClose();
        }}
      >
        <Field label="Why was it lost?">
          {(id) => (
            <select
              id={id}
              className={inputClass}
              value={reason}
              onChange={(event) => setReason(event.target.value as LostReason)}
            >
              {LOST_REASONS.map((r) => (
                <option key={r.value} value={r.value}>
                  {r.label}
                </option>
              ))}
            </select>
          )}
        </Field>
        <Field label="Note (optional)">
          {(id) => (
            <textarea
              id={id}
              className={`${inputClass} min-h-16`}
              value={note}
              onChange={(event) => setNote(event.target.value)}
            />
          )}
        </Field>
        <p className="text-sm text-stone-500">The open next step will be cancelled.</p>
        <ErrorBanner error={lose.error} />
        <div className="flex justify-end gap-2">
          <Button variant="secondary" onClick={onClose}>
            Cancel
          </Button>
          <Button type="submit" variant="danger" busy={lose.isPending}>
            Mark as lost
          </Button>
        </div>
      </form>
    </Modal>
  );
}

function ReopenDialog({ deal, onClose }: { deal: DealDetail; onClose: () => void }) {
  const { today } = useSession();
  const [step, setStep] = useState<NextStepInput>({ title: "", due_date: addDays(today, 1) });
  const reopen = useAction(() => api.post(`/deals/${deal.id}/reopen`, { next_step: step }));
  const errors = reopen.error instanceof ApiError ? reopen.error.fieldErrors : {};
  return (
    <Modal title="Reopen deal" onClose={onClose}>
      <form
        className="flex flex-col gap-4"
        onSubmit={async (event) => {
          event.preventDefault();
          await reopen.mutateAsync(undefined);
          onClose();
        }}
      >
        <p className="text-sm text-stone-600">
          It goes back to <strong>{deal.stage.name}</strong>. What&apos;s the plan now?
        </p>
        <NextStepFields value={step} onChange={setStep} errors={errors} />
        <ErrorBanner error={reopen.error} />
        <div className="flex justify-end gap-2">
          <Button variant="secondary" onClick={onClose}>
            Cancel
          </Button>
          <Button type="submit" busy={reopen.isPending} disabled={!step.title.trim()}>
            Reopen
          </Button>
        </div>
      </form>
    </Modal>
  );
}

const EVENT_TEXT: Record<string, (from: string | null, to: string | null) => string> = {
  created: (_f, to) => `Created in ${to}`,
  moved: (from, to) => `Moved ${from} → ${to}`,
  won: () => "Won",
  lost: () => "Lost",
  reopened: (_f, to) => `Reopened in ${to}`,
};

export function DealPage() {
  const id = Number(useParams().id);
  const me = useSession();
  const navigate = useNavigate();
  const deal = useDeal(id);
  const stages = useStages();
  const activities = useActivities({ deal_id: id });
  const tasks = useTasks({ deal_id: id, scope: "all", status: "open" });
  const [dialog, setDialog] = useState<"edit" | "lose" | "reopen" | null>(null);
  const move = useAction((stageId: number) => api.post(`/deals/${id}/move`, { stage_id: stageId }));
  const win = useAction(() => api.post(`/deals/${id}/win`));
  const remove = useAction(() => api.del(`/deals/${id}`));

  if (deal.isPending) return <Loading />;
  if (deal.error) return <ErrorBanner error={deal.error} />;
  const d = deal.data;
  const canEdit = isAdmin(me) || d.owner.id === me.user.id;
  const currency = me.workspace.currency;
  const otherTasks = (tasks.data ?? []).filter((t) => !t.is_next_step);

  return (
    <>
      <nav className="mb-2 text-sm text-stone-500">
        <Link to="/pipeline" className="hover:text-ember-800">
          Pipeline
        </Link>{" "}
        / {d.title}
      </nav>
      <PageHeader
        title={d.title}
        subtitle={
          <span className="flex flex-wrap items-center gap-2">
            <StatusBadge deal={d} />
            <span className="font-semibold text-stone-800 tabular-nums">
              {formatMoney(d.value_cents, currency)}
            </span>
            {d.status === "open" ? (
              <span>· {formatMoney(d.weighted_cents, currency)} weighted</span>
            ) : null}
            {d.status === "lost" && d.lost_reason ? (
              <span>· {labelFor(LOST_REASONS, d.lost_reason)}</span>
            ) : null}
          </span>
        }
        actions={
          canEdit ? (
            <>
              <Button variant="secondary" onClick={() => setDialog("edit")}>
                Edit
              </Button>
              {d.status === "open" ? (
                <>
                  <Button variant="danger" onClick={() => setDialog("lose")}>
                    Lost
                  </Button>
                  <Button
                    variant="success"
                    busy={win.isPending}
                    onClick={() => win.mutate(undefined)}
                  >
                    Won
                  </Button>
                </>
              ) : (
                <Button onClick={() => setDialog("reopen")}>Reopen</Button>
              )}
            </>
          ) : null
        }
      />
      <ErrorBanner error={win.error ?? move.error ?? remove.error} />
      {stages.data ? (
        <div className="mb-5">
          <StageStepper
            stages={stages.data}
            deal={d}
            onMove={canEdit ? (stageId) => move.mutate(stageId) : undefined}
            busy={move.isPending}
          />
        </div>
      ) : null}
      <div className="grid grid-cols-[minmax(0,1fr)] gap-6 lg:grid-cols-[minmax(0,1fr)_20rem]">
        <div className="flex min-w-0 flex-col gap-6">
          <AttentionBadges deal={d} />
          <NextStepCard deal={d} />
          <Card title="Activity">
            <ActivityComposer subject={{ deal_id: d.id }} />
            <div className="mt-5">
              {activities.data ? <Timeline activities={activities.data} /> : <Loading />}
            </div>
          </Card>
        </div>
        <div className="flex flex-col gap-6">
          <Card title="Details">
            <dl className="grid grid-cols-[7rem_1fr] gap-x-3 gap-y-2 text-sm">
              <dt className="text-stone-500">Company</dt>
              <dd>
                {d.company ? (
                  <Link
                    to={`/companies/${d.company.id}`}
                    className="text-ember-800 hover:underline"
                  >
                    {d.company.name}
                  </Link>
                ) : (
                  "–"
                )}
              </dd>
              <dt className="text-stone-500">Contact</dt>
              <dd>
                {d.contact ? (
                  <Link to={`/contacts/${d.contact.id}`} className="text-ember-800 hover:underline">
                    {d.contact.name}
                  </Link>
                ) : (
                  "–"
                )}
              </dd>
              <dt className="text-stone-500">Owner</dt>
              <dd>{d.owner.name}</dd>
              <dt className="text-stone-500">Expected close</dt>
              <dd>
                {d.expected_close_date
                  ? formatDay(d.expected_close_date, { year: "numeric" })
                  : "–"}
              </dd>
              <dt className="text-stone-500">Source</dt>
              <dd>{labelFor(SOURCES, d.source)}</dd>
              <dt className="text-stone-500">In stage</dt>
              <dd>{d.attention.days_in_stage} days</dd>
              <dt className="text-stone-500">Last touch</dt>
              <dd>
                {d.attention.days_since_activity === 0
                  ? "Today"
                  : `${d.attention.days_since_activity} days ago`}
              </dd>
              {d.lost_note ? (
                <>
                  <dt className="text-stone-500">Lost note</dt>
                  <dd>{d.lost_note}</dd>
                </>
              ) : null}
            </dl>
          </Card>
          {otherTasks.length ? (
            <Card title="Other tasks">
              <ul className="divide-y divide-stone-100">
                {otherTasks.map((task) => (
                  <TaskRow key={task.id} task={task} showDeal={false} />
                ))}
              </ul>
            </Card>
          ) : null}
          <Card title="History">
            <ol className="flex flex-col gap-2 text-sm">
              {d.events.map((event) => (
                <li key={event.id} className="flex justify-between gap-3">
                  <span>{EVENT_TEXT[event.kind]?.(event.from_stage, event.to_stage)}</span>
                  <span className="shrink-0 text-xs text-stone-500">
                    {formatDateTime(event.at, me.workspace.timezone)}
                  </span>
                </li>
              ))}
            </ol>
          </Card>
          {isAdmin(me) ? (
            <Button
              variant="ghost"
              className="self-start text-red-700"
              onClick={async () => {
                if (window.confirm(`Delete “${d.title}”? This can't be undone.`)) {
                  await remove.mutateAsync(undefined);
                  navigate("/deals", { replace: true });
                }
              }}
            >
              Delete deal
            </Button>
          ) : null}
        </div>
      </div>
      {dialog === "edit" ? (
        <Modal title="Edit deal" onClose={() => setDialog(null)}>
          <DealForm deal={d} onSaved={() => setDialog(null)} onCancel={() => setDialog(null)} />
        </Modal>
      ) : null}
      {dialog === "lose" ? <LoseDialog deal={d} onClose={() => setDialog(null)} /> : null}
      {dialog === "reopen" ? <ReopenDialog deal={d} onClose={() => setDialog(null)} /> : null}
    </>
  );
}
