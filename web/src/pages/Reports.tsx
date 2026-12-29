import { useState } from "react";

import { useForecast, usePerformance } from "../api/hooks";
import type { Forecast, Performance } from "../api/types";
import { Card, ErrorBanner, Loading, PageHeader, Tabs } from "../components/ui";
import { formatMoney, labelFor, LOST_REASONS, monthLabel, percent } from "../lib/format";

// Two series, validated for colour-vision deficiency with the dataviz palette checker.
const WEIGHTED = "#c2410c";
const WON = "#0d9488";

function Legend() {
  return (
    <div className="flex gap-4 text-xs text-stone-600">
      {[
        { color: WEIGHTED, label: "Weighted pipeline (by close month)" },
        { color: WON, label: "Won" },
      ].map((item) => (
        <span key={item.label} className="inline-flex items-center gap-1.5">
          <span aria-hidden className="h-2.5 w-2.5 rounded-sm" style={{ background: item.color }} />
          {item.label}
        </span>
      ))}
    </div>
  );
}

function ForecastChart({ data }: { data: Forecast }) {
  const [hover, setHover] = useState<string | null>(null);
  const max = Math.max(1, ...data.months.flatMap((m) => [m.weighted_cents, m.won_cents]));
  const money = (cents: number) => formatMoney(cents, data.currency, true);
  const active = data.months.find((m) => m.month === hover);
  return (
    <figure>
      <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
        <Legend />
        <p className="min-h-4 text-xs text-stone-600" aria-live="polite">
          {active
            ? `${monthLabel(active.month)}: ${money(active.weighted_cents)} weighted of ${money(active.open_cents)} open (${active.open_count} deals${active.slipped_count ? `, ${active.slipped_count} slipped` : ""}) · ${money(active.won_cents)} won`
            : "Hover a month for details"}
        </p>
      </div>
      <div className="relative h-52 border-b border-stone-200" aria-hidden>
        <div className="absolute inset-x-0 top-0 border-t border-stone-100" />
        <div className="absolute inset-x-0 top-1/2 border-t border-stone-100" />
        <div className="relative flex h-full items-end gap-2">
          {data.months.map((m) => (
            <div
              key={m.month}
              className={`flex h-full flex-1 items-end justify-center gap-0.5 rounded-t-md ${hover === m.month ? "bg-stone-100" : ""}`}
              onMouseEnter={() => setHover(m.month)}
              onMouseLeave={() => setHover(null)}
            >
              {[
                { value: m.weighted_cents, color: WEIGHTED },
                { value: m.won_cents, color: WON },
              ].map((bar, i) => (
                <div
                  key={i}
                  className="w-full max-w-6 rounded-t"
                  style={{
                    height: `${(bar.value / max) * 100}%`,
                    minHeight: bar.value ? 2 : 0,
                    background: bar.color,
                  }}
                />
              ))}
            </div>
          ))}
        </div>
      </div>
      <div className="mt-1 flex gap-2 text-center text-xs text-stone-500" aria-hidden>
        {data.months.map((m) => (
          <span key={m.month} className="flex-1">
            {monthLabel(m.month)}
          </span>
        ))}
      </div>
      <figcaption className="sr-only">
        Forecast by month; the table below has the numbers.
      </figcaption>
      <div className="mt-4 overflow-x-auto">
        <table className="w-full min-w-[32rem] text-sm">
          <caption className="sr-only">Forecast by month</caption>
          <thead className="text-xs text-stone-500 uppercase">
            <tr>
              <th className="py-1 text-left font-medium">Month</th>
              <th className="py-1 text-right font-medium">Open deals</th>
              <th className="py-1 text-right font-medium">Open value</th>
              <th className="py-1 text-right font-medium">Weighted</th>
              <th className="py-1 text-right font-medium">Won</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-stone-100 tabular-nums">
            {data.months.map((m) => (
              <tr key={m.month}>
                <td className="py-1.5">
                  {monthLabel(m.month)}
                  {m.slipped_count ? (
                    <span className="ml-2 text-xs text-amber-800">{m.slipped_count} slipped</span>
                  ) : null}
                </td>
                <td className="py-1.5 text-right">{m.open_count}</td>
                <td className="py-1.5 text-right">{money(m.open_cents)}</td>
                <td className="py-1.5 text-right">{money(m.weighted_cents)}</td>
                <td className="py-1.5 text-right">{money(m.won_cents)}</td>
              </tr>
            ))}
            {data.unscheduled_count ? (
              <tr className="text-stone-500">
                <td className="py-1.5">No close date</td>
                <td className="py-1.5 text-right">{data.unscheduled_count}</td>
                <td className="py-1.5 text-right">{money(data.unscheduled_cents)}</td>
                <td className="py-1.5 text-right">{money(data.unscheduled_weighted_cents)}</td>
                <td className="py-1.5 text-right">–</td>
              </tr>
            ) : null}
          </tbody>
        </table>
      </div>
    </figure>
  );
}

function HBars({
  rows,
  label,
}: {
  rows: { name: string; value: number; display: string; note?: string }[];
  label: string;
}) {
  const max = Math.max(1, ...rows.map((r) => r.value));
  return (
    <ul className="flex flex-col gap-2" aria-label={label}>
      {rows.map((row) => (
        <li key={row.name} className="grid grid-cols-[9.5rem_1fr] items-center gap-3 text-sm">
          <span className="truncate text-stone-700" title={row.name}>
            {row.name}
          </span>
          <span className="flex items-center gap-2" title={row.note}>
            <span
              aria-hidden
              className="h-4 rounded-r"
              style={{
                width: `${(row.value / max) * 85}%`,
                minWidth: row.value ? 3 : 0,
                background: WEIGHTED,
              }}
            />
            <span className="text-xs whitespace-nowrap text-stone-700 tabular-nums">
              {row.display}
            </span>
          </span>
        </li>
      ))}
    </ul>
  );
}

function PerformanceView({ data }: { data: Performance }) {
  const money = (cents: number | null) =>
    cents === null ? "–" : formatMoney(cents, data.currency, true);
  const reasons = Object.entries(data.lost_reasons).sort((a, b) => b[1] - a[1]);
  return (
    <div className="grid grid-cols-[minmax(0,1fr)] gap-6 lg:grid-cols-2">
      <div className="grid grid-cols-2 gap-3 lg:col-span-2 lg:grid-cols-4">
        {[
          {
            label: "Win rate",
            value: percent(data.win_rate),
            hint: `${data.won_count} won · ${data.lost_count} lost`,
          },
          { label: "Won value", value: money(data.won_cents) },
          { label: "Average deal won", value: money(data.average_won_cents) },
          {
            label: "Days to close",
            value: data.average_cycle_days === null ? "–" : String(data.average_cycle_days),
            hint: "Average for won deals",
          },
        ].map((stat) => (
          <div key={stat.label} className="rounded-xl bg-white p-4 shadow-sm ring-1 ring-stone-200">
            <p className="text-xs font-medium tracking-wide text-stone-500 uppercase">
              {stat.label}
            </p>
            <p className="mt-1 text-2xl font-semibold tabular-nums">{stat.value}</p>
            {stat.hint ? <p className="text-xs text-stone-500">{stat.hint}</p> : null}
          </div>
        ))}
      </div>
      <Card title="Stage funnel">
        <p className="mb-3 text-xs text-stone-500">
          Deals created since {data.since} that reached each stage (a win counts as reaching all of
          them), with the share that went on to the next.
        </p>
        <HBars
          label="Deals reaching each stage"
          rows={data.funnel.map((step) => ({
            name: step.stage.name,
            value: step.reached,
            display:
              step.conversion_to_next === null
                ? String(step.reached)
                : `${step.reached} · ${percent(step.conversion_to_next)} on`,
          }))}
        />
      </Card>
      <Card title="Why deals were lost">
        {reasons.length ? (
          <HBars
            label="Lost reasons"
            rows={reasons.map(([reason, count]) => ({
              name: labelFor(LOST_REASONS, reason),
              value: count,
              display: String(count),
            }))}
          />
        ) : (
          <p className="text-sm text-stone-500">No lost deals in this period.</p>
        )}
      </Card>
      <Card title="By owner" className="lg:col-span-2">
        <div className="overflow-x-auto">
          <table className="w-full min-w-[28rem] text-sm">
            <thead className="text-xs text-stone-500 uppercase">
              <tr>
                <th className="py-1 text-left font-medium">Owner</th>
                <th className="py-1 text-right font-medium">Won</th>
                <th className="py-1 text-right font-medium">Lost</th>
                <th className="py-1 text-right font-medium">Win rate</th>
                <th className="py-1 text-right font-medium">Won value</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-stone-100 tabular-nums">
              {data.by_owner.map((row) => (
                <tr key={row.owner.id}>
                  <td className="py-1.5">{row.owner.name}</td>
                  <td className="py-1.5 text-right">{row.won_count}</td>
                  <td className="py-1.5 text-right">{row.lost_count}</td>
                  <td className="py-1.5 text-right">{percent(row.win_rate)}</td>
                  <td className="py-1.5 text-right">{money(row.won_cents)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  );
}

export function ReportsPage() {
  const [days, setDays] = useState<"30" | "90" | "180" | "365">("90");
  const forecast = useForecast(6);
  const performance = usePerformance(Number(days));
  return (
    <>
      <PageHeader title="Reports" subtitle="Forecast ahead, and how the last few months went." />
      <Card title="Forecast, next six months" className="mb-6">
        {forecast.isPending ? (
          <Loading />
        ) : forecast.error ? (
          <ErrorBanner error={forecast.error} />
        ) : (
          <ForecastChart data={forecast.data} />
        )}
      </Card>
      <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-lg font-semibold">Performance</h2>
        <Tabs
          label="Period"
          value={days}
          onChange={setDays}
          options={[
            { value: "30", label: "30 days" },
            { value: "90", label: "90 days" },
            { value: "180", label: "6 months" },
            { value: "365", label: "1 year" },
          ]}
        />
      </div>
      {performance.isPending ? (
        <Loading />
      ) : performance.error ? (
        <ErrorBanner error={performance.error} />
      ) : (
        <PerformanceView data={performance.data} />
      )}
    </>
  );
}
