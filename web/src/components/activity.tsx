import { useState } from "react";
import { Link } from "react-router";

import { api } from "../api/client";
import { useAction } from "../api/hooks";
import type { Activity, ActivityKind } from "../api/types";
import { formatDateTime } from "../lib/format";
import { useSession } from "../lib/session";
import { Button, EmptyState, ErrorBanner, inputClass } from "./ui";

const KINDS: { value: Exclude<ActivityKind, "system">; label: string; icon: string }[] = [
  { value: "call", label: "Call", icon: "☎" },
  { value: "email", label: "Email", icon: "✉" },
  { value: "meeting", label: "Meeting", icon: "◷" },
  { value: "note", label: "Note", icon: "✎" },
];

const ICONS: Record<ActivityKind, string> = {
  call: "☎",
  email: "✉",
  meeting: "◷",
  note: "✎",
  system: "•",
};

export function ActivityComposer({
  subject,
}: {
  subject: { deal_id?: number; contact_id?: number; company_id?: number };
}) {
  const [kind, setKind] = useState<Exclude<ActivityKind, "system">>("call");
  const [body, setBody] = useState("");
  const log = useAction((input: { kind: string; body: string }) =>
    api.post("/activities", { ...input, ...subject }),
  );
  return (
    <form
      className="flex flex-col gap-2"
      onSubmit={async (event) => {
        event.preventDefault();
        await log.mutateAsync({ kind, body });
        setBody("");
      }}
    >
      <div className="flex flex-wrap gap-1" role="radiogroup" aria-label="Activity type">
        {KINDS.map((option) => (
          <button
            key={option.value}
            type="button"
            role="radio"
            aria-checked={kind === option.value}
            onClick={() => setKind(option.value)}
            className={`rounded-full px-3 py-1 text-xs font-medium ring-1 ${kind === option.value ? "bg-stone-900 text-white ring-stone-900" : "bg-white text-stone-700 ring-stone-300 hover:bg-stone-100"}`}
          >
            <span aria-hidden>{option.icon}</span> {option.label}
          </button>
        ))}
      </div>
      <label className="sr-only" htmlFor="activity-body">
        What happened?
      </label>
      <textarea
        id="activity-body"
        className={`${inputClass} min-h-20`}
        placeholder="What happened? Logging a touch keeps the deal warm."
        value={body}
        onChange={(event) => setBody(event.target.value)}
      />
      <ErrorBanner error={log.error} />
      <div>
        <Button type="submit" size="sm" busy={log.isPending} disabled={!body.trim()}>
          Log {KINDS.find((k) => k.value === kind)?.label.toLowerCase()}
        </Button>
      </div>
    </form>
  );
}

export function Timeline({
  activities,
  showSubject = false,
}: {
  activities: Activity[];
  showSubject?: boolean;
}) {
  const { workspace, user } = useSession();
  const remove = useAction((id: number) => api.del(`/activities/${id}`));
  if (activities.length === 0) return <EmptyState title="Nothing logged yet" />;
  return (
    <ol className="flex flex-col gap-3">
      {activities.map((activity) => {
        const system = activity.kind === "system";
        const canDelete = !system && (activity.user?.id === user.id || user.role !== "member");
        return (
          <li key={activity.id} className="flex gap-3">
            <span
              aria-hidden
              className={`mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-full text-sm ${system ? "bg-stone-100 text-stone-400" : "bg-ember-100 text-ember-800"}`}
            >
              {ICONS[activity.kind]}
            </span>
            <div className="min-w-0 flex-1">
              <p
                className={`text-sm whitespace-pre-line ${system ? "text-stone-500" : "text-stone-800"}`}
              >
                {activity.body}
              </p>
              <p className="mt-0.5 flex flex-wrap gap-x-2 text-xs text-stone-500">
                <span className="capitalize">{system ? "Keepwarm" : activity.kind}</span>
                <span>{formatDateTime(activity.occurred_at, workspace.timezone)}</span>
                {activity.user && !system ? <span>{activity.user.name}</span> : null}
                {showSubject && activity.deal ? (
                  <Link to={`/deals/${activity.deal.id}`} className="hover:text-ember-800">
                    {activity.deal.title}
                  </Link>
                ) : null}
                {canDelete ? (
                  <button
                    type="button"
                    className="text-stone-400 hover:text-red-700"
                    onClick={() => remove.mutate(activity.id)}
                  >
                    Delete
                  </button>
                ) : null}
              </p>
            </div>
          </li>
        );
      })}
      {remove.error ? <ErrorBanner error={remove.error} /> : null}
    </ol>
  );
}
