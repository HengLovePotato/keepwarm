import { useState } from "react";
import { Link } from "react-router";

import { api } from "../api/client";
import { useAction, useBoard, useUsers } from "../api/hooks";
import { DealCard } from "../components/deal";
import { ErrorBanner, Loading, PageHeader, inputClass } from "../components/ui";
import { formatMoney } from "../lib/format";
import { useSession } from "../lib/session";

export function PipelinePage() {
  const { user } = useSession();
  const [ownerId, setOwnerId] = useState<number | null>(null);
  const [dropTarget, setDropTarget] = useState<number | null>(null);
  const board = useBoard(ownerId);
  const users = useUsers();
  const move = useAction(({ dealId, stageId }: { dealId: number; stageId: number }) =>
    api.post(`/deals/${dealId}/move`, { stage_id: stageId }),
  );

  if (board.isPending) return <Loading />;
  if (board.error) return <ErrorBanner error={board.error} />;
  const { columns, currency } = board.data;
  const stages = columns.map((c) => c.stage);
  const total = columns.reduce((sum, c) => sum + c.total_cents, 0);
  const weighted = columns.reduce((sum, c) => sum + c.weighted_cents, 0);

  return (
    <>
      <PageHeader
        title="Pipeline"
        subtitle={`${formatMoney(total, currency)} open · ${formatMoney(weighted, currency)} weighted. Drag a card or use its stage menu to move it.`}
        actions={
          <>
            <label className="sr-only" htmlFor="owner-filter">
              Show deals for
            </label>
            <select
              id="owner-filter"
              className={inputClass.replace("w-full", "w-auto")}
              value={ownerId ?? ""}
              onChange={(event) =>
                setOwnerId(event.target.value ? Number(event.target.value) : null)
              }
            >
              <option value="">Everyone</option>
              <option value={user.id}>My deals</option>
              {(users.data ?? [])
                .filter((u) => u.active && u.id !== user.id)
                .map((u) => (
                  <option key={u.id} value={u.id}>
                    {u.name}
                  </option>
                ))}
            </select>
            <Link
              to="/deals/new"
              className="rounded-lg bg-ember-700 px-3.5 py-2 text-sm font-medium text-white hover:bg-ember-800"
            >
              New deal
            </Link>
          </>
        }
      />
      <ErrorBanner error={move.error} />
      <div className="-mx-4 flex snap-x gap-3 overflow-x-auto px-4 pb-4 sm:-mx-6 sm:px-6 lg:-mx-8 lg:px-8">
        {columns.map((column) => (
          <section
            key={column.stage.id}
            aria-label={column.stage.name}
            onDragOver={(event) => {
              event.preventDefault();
              setDropTarget(column.stage.id);
            }}
            onDragLeave={() => setDropTarget(null)}
            onDrop={(event) => {
              event.preventDefault();
              setDropTarget(null);
              const dealId = Number(event.dataTransfer.getData("text/x-deal-id"));
              const deal = column.deals.find((d) => d.id === dealId);
              if (dealId && !deal) move.mutate({ dealId, stageId: column.stage.id });
            }}
            className={`flex w-72 shrink-0 snap-start flex-col rounded-xl p-2 transition-colors ${dropTarget === column.stage.id ? "bg-ember-100" : "bg-stone-200/50"}`}
          >
            <header className="px-1.5 pt-1 pb-2">
              <div className="flex items-baseline justify-between gap-2">
                <h2 className="font-semibold text-stone-800">{column.stage.name}</h2>
                <span className="text-xs text-stone-500">
                  {column.stage.probability}% · cold after {column.stage.rot_days}d
                </span>
              </div>
              <p className="text-xs text-stone-600 tabular-nums">
                {column.deals.length} {column.deals.length === 1 ? "deal" : "deals"} ·{" "}
                {formatMoney(column.total_cents, currency, true)} ·{" "}
                <span title="Weighted value">
                  {formatMoney(column.weighted_cents, currency, true)} weighted
                </span>
              </p>
            </header>
            <div className="flex min-h-24 flex-col gap-2">
              {column.deals.map((deal) => (
                <DealCard
                  key={deal.id}
                  deal={deal}
                  stages={stages}
                  draggable
                  onMove={(stageId) => move.mutate({ dealId: deal.id, stageId })}
                />
              ))}
              {column.deals.length === 0 ? (
                <p className="px-2 py-6 text-center text-xs text-stone-500">No deals here</p>
              ) : null}
            </div>
          </section>
        ))}
      </div>
    </>
  );
}
