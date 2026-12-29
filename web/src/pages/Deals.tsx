import { useState } from "react";
import { Link, useLocation, useNavigate, useSearchParams } from "react-router";

import { useDeals } from "../api/hooks";
import type { Ref } from "../api/types";
import { AttentionBadges, StatusBadge } from "../components/deal";
import { DealForm } from "../components/forms";
import {
  Card,
  EmptyState,
  ErrorBanner,
  Loading,
  PageHeader,
  Tabs,
  inputClass,
} from "../components/ui";
import { formatMoney, relativeDay } from "../lib/format";
import { useSession } from "../lib/session";

type StatusTab = "open" | "won" | "lost" | "all";

export function DealsPage() {
  const { workspace, today } = useSession();
  const [params, setParams] = useSearchParams();
  const status = (params.get("status") as StatusTab) ?? "open";
  const [q, setQ] = useState(params.get("q") ?? "");
  const deals = useDeals({
    status: status === "all" ? undefined : status,
    q: params.get("q") ?? undefined,
    limit: 100,
  });
  return (
    <>
      <PageHeader
        title="Deals"
        actions={
          <Link
            to="/deals/new"
            className="rounded-lg bg-ember-700 px-3.5 py-2 text-sm font-medium text-white hover:bg-ember-800"
          >
            New deal
          </Link>
        }
      />
      <div className="mb-4 flex flex-wrap items-center gap-3">
        <Tabs<StatusTab>
          label="Deal status"
          value={status}
          onChange={(value) => setParams({ status: value, q })}
          options={[
            { value: "open", label: "Open" },
            { value: "won", label: "Won" },
            { value: "lost", label: "Lost" },
            { value: "all", label: "All" },
          ]}
        />
        <form
          role="search"
          onSubmit={(event) => {
            event.preventDefault();
            setParams({ status, q });
          }}
          className="flex-1 sm:max-w-xs"
        >
          <label htmlFor="deal-search" className="sr-only">
            Search deals
          </label>
          <input
            id="deal-search"
            type="search"
            className={inputClass}
            placeholder="Search by deal, company or contact"
            value={q}
            onChange={(event) => setQ(event.target.value)}
          />
        </form>
      </div>
      {deals.isPending ? (
        <Loading />
      ) : deals.error ? (
        <ErrorBanner error={deals.error} />
      ) : deals.data.items.length === 0 ? (
        <EmptyState title="No deals found" />
      ) : (
        <Card className="overflow-x-auto p-0">
          <table className="w-full min-w-[44rem] text-left text-sm">
            <thead className="border-b border-stone-200 text-xs text-stone-500 uppercase">
              <tr>
                <th className="px-4 py-2 font-medium">Deal</th>
                <th className="px-4 py-2 font-medium">Stage</th>
                <th className="px-4 py-2 text-right font-medium">Value</th>
                <th className="px-4 py-2 font-medium">Next step</th>
                <th className="px-4 py-2 font-medium">Owner</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-stone-100">
              {deals.data.items.map((deal) => (
                <tr key={deal.id} className="align-top hover:bg-stone-50">
                  <td className="px-4 py-2.5">
                    <Link to={`/deals/${deal.id}`} className="font-medium hover:text-ember-800">
                      {deal.title}
                    </Link>
                    <p className="text-xs text-stone-500">
                      {[deal.company?.name, deal.contact?.name].filter(Boolean).join(" · ")}
                    </p>
                    <div className="mt-1">
                      <AttentionBadges deal={deal} />
                    </div>
                  </td>
                  <td className="px-4 py-2.5">
                    <StatusBadge deal={deal} />
                  </td>
                  <td className="px-4 py-2.5 text-right tabular-nums">
                    {formatMoney(deal.value_cents, workspace.currency)}
                  </td>
                  <td className="px-4 py-2.5 text-stone-600">
                    {deal.next_step ? (
                      <>
                        {deal.next_step.title}
                        <span className="block text-xs text-stone-500">
                          {relativeDay(deal.next_step.due_date, today)}
                        </span>
                      </>
                    ) : (
                      "–"
                    )}
                  </td>
                  <td className="px-4 py-2.5 text-stone-600">{deal.owner.name}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="border-t border-stone-100 px-4 py-2 text-xs text-stone-500">
            Showing {deals.data.items.length} of {deals.data.total}
          </p>
        </Card>
      )}
    </>
  );
}

export function NewDealPage() {
  const navigate = useNavigate();
  const location = useLocation();
  const preset = (location.state as { contact?: Ref; company?: Ref } | null) ?? {};
  return (
    <>
      <PageHeader
        title="New deal"
        subtitle="Every deal starts with a plan: add its first next step."
      />
      <Card className="max-w-2xl">
        <DealForm
          initial={{ contact: preset.contact ?? null, company: preset.company ?? null }}
          onSaved={(deal) => navigate(`/deals/${deal.id}`)}
          onCancel={() => navigate(-1)}
        />
      </Card>
    </>
  );
}
