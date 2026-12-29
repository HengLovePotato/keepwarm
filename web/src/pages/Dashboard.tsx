import { Link } from "react-router";

import { useDashboard } from "../api/hooks";
import { AttentionBadges, Heat } from "../components/deal";
import { TaskRow } from "../components/tasks";
import { Card, EmptyState, ErrorBanner, Loading, PageHeader } from "../components/ui";
import { formatDay, formatMoney, relativeDay } from "../lib/format";
import { useSession } from "../lib/session";

function Stat({ label, value, hint }: { label: string; value: string; hint?: string }) {
  return (
    <div className="rounded-xl bg-white p-4 shadow-sm ring-1 ring-stone-200">
      <p className="text-xs font-medium tracking-wide text-stone-500 uppercase">{label}</p>
      <p className="mt-1 text-2xl font-semibold tabular-nums">{value}</p>
      {hint ? <p className="mt-0.5 text-xs text-stone-500">{hint}</p> : null}
    </div>
  );
}

export function DashboardPage() {
  const { user, today } = useSession();
  const board = useDashboard();
  if (board.isPending) return <Loading />;
  if (board.error) return <ErrorBanner error={board.error} />;
  const d = board.data;
  const money = (cents: number) => formatMoney(cents, d.currency, true);
  const tasks = [...d.my_overdue, ...d.my_today];
  return (
    <>
      <PageHeader
        title={`Today, ${formatDay(today, { weekday: "long" })}`}
        subtitle={`Hi ${user.name.split(" ")[0]}. Here's what keeps your deals warm today.`}
        actions={
          <Link
            to="/deals/new"
            className="rounded-lg bg-ember-700 px-3.5 py-2 text-sm font-medium text-white hover:bg-ember-800"
          >
            New deal
          </Link>
        }
      />
      <div className="mb-6 grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Stat label="Open deals" value={String(d.open_count)} />
        <Stat label="Open pipeline" value={money(d.open_cents)} />
        <Stat
          label="Weighted this month"
          value={money(d.weighted_this_month_cents)}
          hint="Value × stage probability"
        />
        <Stat label="Won this month" value={money(d.won_this_month_cents)} />
      </div>
      <div className="grid grid-cols-[minmax(0,1fr)] gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.2fr)]">
        <Card
          title={`Your tasks (${tasks.length})`}
          action={
            <Link to="/tasks" className="text-sm text-ember-800 hover:underline">
              All tasks
            </Link>
          }
        >
          {tasks.length === 0 ? (
            <EmptyState title="Nothing due today">
              Enjoy the quiet, or get ahead on tomorrow.
            </EmptyState>
          ) : (
            <>
              {d.my_overdue.length ? (
                <p className="text-xs font-semibold tracking-wide text-red-700 uppercase">
                  Overdue ({d.my_overdue.length})
                </p>
              ) : null}
              <ul className="divide-y divide-stone-100">
                {tasks.map((task) => (
                  <TaskRow key={task.id} task={task} />
                ))}
              </ul>
            </>
          )}
        </Card>
        <Card
          title="Needs attention"
          action={
            <Link to="/pipeline" className="text-sm text-ember-800 hover:underline">
              Pipeline
            </Link>
          }
        >
          {d.needs_attention.length === 0 ? (
            <EmptyState title="Every deal is warm">
              Each open deal has a plan and recent activity.
            </EmptyState>
          ) : (
            <ul className="divide-y divide-stone-100">
              {d.needs_attention.map((deal) => (
                <li key={deal.id} className="py-3">
                  <div className="flex items-start justify-between gap-3">
                    <div className="min-w-0">
                      <Link
                        to={`/deals/${deal.id}`}
                        className="font-medium text-stone-900 hover:text-ember-800"
                      >
                        <Heat deal={deal} /> {deal.title}
                      </Link>
                      <p className="truncate text-xs text-stone-500">
                        {[deal.company?.name, deal.stage.name, deal.owner.name]
                          .filter(Boolean)
                          .join(" · ")}
                        {deal.next_step
                          ? ` · next: ${deal.next_step.title} (${relativeDay(deal.next_step.due_date, today)})`
                          : ""}
                      </p>
                    </div>
                    <span className="shrink-0 text-sm font-semibold tabular-nums">
                      {formatMoney(deal.value_cents, d.currency)}
                    </span>
                  </div>
                  <div className="mt-1.5">
                    <AttentionBadges deal={deal} />
                  </div>
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>
    </>
  );
}
