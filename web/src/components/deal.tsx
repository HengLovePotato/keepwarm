import { Link } from "react-router";

import type { Deal, Flag, Stage } from "../api/types";
import { formatMoney, relativeDay } from "../lib/format";
import { useSession } from "../lib/session";
import { Avatar, Badge } from "./ui";

const FLAG_TEXT: Record<Flag, string> = {
  no_next_step: "No next step",
  next_step_overdue: "Next step overdue",
  stale: "Going cold",
  close_date_passed: "Close date passed",
};

export function AttentionBadges({ deal }: { deal: Deal }) {
  if (deal.status !== "open" || deal.attention.flags.length === 0) return null;
  return (
    <span className="flex flex-wrap gap-1">
      {deal.attention.flags.map((flag) => (
        <Badge
          key={flag}
          tone={flag === "stale" ? "frost" : flag === "close_date_passed" ? "amber" : "red"}
          title={
            flag === "stale"
              ? `No activity for ${deal.attention.days_since_activity} days`
              : undefined
          }
        >
          {flag === "stale"
            ? `${FLAG_TEXT[flag]} · ${deal.attention.days_since_activity}d`
            : FLAG_TEXT[flag]}
        </Badge>
      ))}
    </span>
  );
}

/** Warm, cooling or cold: a quick read of how much attention a deal needs. */
export function Heat({ deal }: { deal: Deal }) {
  const flags = deal.attention.flags;
  const urgent = flags.includes("no_next_step") || flags.includes("next_step_overdue");
  const level =
    deal.status !== "open"
      ? null
      : urgent && flags.length > 1
        ? "cold"
        : flags.length
          ? "cooling"
          : "warm";
  if (!level) return null;
  const styles = {
    warm: "bg-ember-500",
    cooling: "bg-amber-400",
    cold: "bg-sky-500",
  } as const;
  const labels = { warm: "Warm", cooling: "Cooling", cold: "Cold" } as const;
  return (
    <span className="inline-flex items-center gap-1 text-xs text-stone-500" title={labels[level]}>
      <span aria-hidden className={`h-2 w-2 rounded-full ${styles[level]}`} />
      <span className="sr-only">{labels[level]}</span>
    </span>
  );
}

export function StatusBadge({ deal }: { deal: Deal }) {
  if (deal.status === "won") return <Badge tone="green">Won</Badge>;
  if (deal.status === "lost") return <Badge tone="stone">Lost</Badge>;
  return <Badge tone="ember">{deal.stage.name}</Badge>;
}

export function DealCard({
  deal,
  stages,
  onMove,
  draggable = false,
}: {
  deal: Deal;
  stages?: Stage[];
  onMove?: (stageId: number) => void;
  draggable?: boolean;
}) {
  const { today, workspace } = useSession();
  const step = deal.next_step;
  const overdue = step ? step.due_date < today : false;
  return (
    <article
      draggable={draggable}
      onDragStart={(event) => {
        event.dataTransfer.setData("text/x-deal-id", String(deal.id));
        event.dataTransfer.effectAllowed = "move";
      }}
      className="group rounded-lg bg-white p-3 shadow-sm ring-1 ring-stone-200 hover:ring-ember-300"
      data-testid="deal-card"
    >
      <div className="flex items-start justify-between gap-2">
        <Link
          to={`/deals/${deal.id}`}
          className="font-medium leading-snug text-stone-900 hover:text-ember-800"
        >
          {deal.title}
        </Link>
        <Heat deal={deal} />
      </div>
      {deal.company || deal.contact ? (
        <p className="mt-0.5 truncate text-xs text-stone-500">
          {[deal.company?.name, deal.contact?.name].filter(Boolean).join(" · ")}
        </p>
      ) : null}
      <div className="mt-2 flex items-center justify-between gap-2">
        <span className="text-sm font-semibold tabular-nums text-stone-800">
          {formatMoney(deal.value_cents, workspace.currency)}
        </span>
        <Avatar name={deal.owner.name} />
      </div>
      {step ? (
        <p
          className={`mt-2 truncate text-xs ${overdue ? "font-medium text-red-700" : "text-stone-600"}`}
        >
          → {step.title} · {relativeDay(step.due_date, today)}
        </p>
      ) : null}
      <div className="mt-2">
        <AttentionBadges deal={deal} />
      </div>
      {stages && onMove ? (
        <label className="mt-2 flex items-center gap-1 text-xs text-stone-500">
          <span className="sr-only">Move {deal.title} to stage</span>
          <select
            className="w-full rounded-md border-0 bg-stone-50 px-1.5 py-1 text-xs ring-1 ring-stone-200"
            value={deal.stage.id}
            onChange={(event) => onMove(Number(event.target.value))}
            aria-label={`Move ${deal.title} to stage`}
          >
            {stages.map((stage) => (
              <option key={stage.id} value={stage.id}>
                {stage.name}
              </option>
            ))}
          </select>
        </label>
      ) : null}
    </article>
  );
}

export function StageStepper({
  stages,
  deal,
  onMove,
  busy,
}: {
  stages: Stage[];
  deal: Deal;
  onMove?: (stageId: number) => void;
  busy?: boolean;
}) {
  const current = stages.findIndex((s) => s.id === deal.stage.id);
  return (
    <ol
      className="flex w-full overflow-hidden rounded-lg ring-1 ring-stone-200"
      aria-label="Stages"
    >
      {stages.map((stage, index) => {
        const reached = index <= current;
        const isCurrent = index === current;
        const clickable = Boolean(onMove) && deal.status === "open" && !isCurrent && !busy;
        return (
          <li key={stage.id} className="min-w-0 flex-1">
            <button
              type="button"
              disabled={!clickable}
              aria-current={isCurrent ? "step" : undefined}
              onClick={() => onMove?.(stage.id)}
              title={clickable ? `Move to ${stage.name}` : stage.name}
              className={`w-full truncate px-2 py-2 text-xs font-medium sm:text-sm ${
                isCurrent
                  ? deal.status === "won"
                    ? "bg-emerald-700 text-white"
                    : deal.status === "lost"
                      ? "bg-stone-500 text-white"
                      : "bg-ember-700 text-white"
                  : reached
                    ? "bg-ember-100 text-ember-900"
                    : "bg-white text-stone-500"
              } ${clickable ? "hover:bg-ember-200 hover:text-ember-900" : ""} border-r border-white last:border-r-0`}
            >
              {stage.name}
              <span className="ml-1 hidden font-normal opacity-75 sm:inline">
                {stage.probability}%
              </span>
            </button>
          </li>
        );
      })}
    </ol>
  );
}
