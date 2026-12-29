import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router";

import { api } from "../api/client";
import {
  useAction,
  useActivities,
  useCompanies,
  useCompany,
  useContacts,
  useDeals,
} from "../api/hooks";
import { ActivityComposer, Timeline } from "../components/activity";
import { StatusBadge } from "../components/deal";
import { CompanyFormModal, ContactFormModal } from "../components/forms";
import {
  Button,
  Card,
  EmptyState,
  ErrorBanner,
  inputClass,
  Loading,
  PageHeader,
} from "../components/ui";
import { formatMoney } from "../lib/format";
import { isAdmin, useSession } from "../lib/session";

export function CompaniesPage() {
  const { workspace } = useSession();
  const [search, setSearch] = useState("");
  const [q, setQ] = useState("");
  const [creating, setCreating] = useState(false);
  const navigate = useNavigate();
  const companies = useCompanies(q, 100);
  return (
    <>
      <PageHeader
        title="Companies"
        actions={<Button onClick={() => setCreating(true)}>New company</Button>}
      />
      <form
        role="search"
        className="mb-4 max-w-sm"
        onSubmit={(event) => {
          event.preventDefault();
          setQ(search);
        }}
      >
        <label htmlFor="company-search" className="sr-only">
          Search companies
        </label>
        <input
          id="company-search"
          type="search"
          className={inputClass}
          placeholder="Name or website"
          value={search}
          onChange={(event) => setSearch(event.target.value)}
        />
      </form>
      {companies.isPending ? (
        <Loading />
      ) : companies.error ? (
        <ErrorBanner error={companies.error} />
      ) : companies.data.items.length === 0 ? (
        <EmptyState title="No companies found" />
      ) : (
        <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
          {companies.data.items.map((c) => (
            <Link
              key={c.id}
              to={`/companies/${c.id}`}
              className="rounded-xl bg-white p-4 shadow-sm ring-1 ring-stone-200 hover:ring-ember-300"
            >
              <p className="font-medium">{c.name}</p>
              <p className="text-xs text-stone-500">{c.domain ?? "no website"}</p>
              <p className="mt-2 text-sm text-stone-600">
                {c.contact_count} contacts · {c.open_deal_count} open deals
                {c.open_cents ? ` · ${formatMoney(c.open_cents, workspace.currency, true)}` : ""}
              </p>
            </Link>
          ))}
        </div>
      )}
      {creating ? (
        <CompanyFormModal
          onClose={() => setCreating(false)}
          onSaved={(company) => navigate(`/companies/${company.id}`)}
        />
      ) : null}
    </>
  );
}

export function CompanyPage() {
  const id = Number(useParams().id);
  const me = useSession();
  const navigate = useNavigate();
  const company = useCompany(id);
  const contacts = useContacts({ company_id: id, limit: 100 });
  const deals = useDeals({ company_id: id, limit: 50 });
  const activities = useActivities({ company_id: id });
  const [dialog, setDialog] = useState<"edit" | "contact" | null>(null);
  const remove = useAction(() => api.del(`/companies/${id}`));
  if (company.isPending) return <Loading />;
  if (company.error) return <ErrorBanner error={company.error} />;
  const c = company.data;
  return (
    <>
      <nav className="mb-2 text-sm text-stone-500">
        <Link to="/companies" className="hover:text-ember-800">
          Companies
        </Link>{" "}
        / {c.name}
      </nav>
      <PageHeader
        title={c.name}
        subtitle={[c.domain, c.phone].filter(Boolean).join(" · ")}
        actions={
          <>
            <Link
              to="/deals/new"
              state={{ company: { id: c.id, name: c.name } }}
              className="rounded-lg px-3.5 py-2 text-sm font-medium ring-1 ring-stone-300 hover:bg-stone-100"
            >
              New deal
            </Link>
            <Button variant="secondary" onClick={() => setDialog("edit")}>
              Edit
            </Button>
          </>
        }
      />
      <div className="grid grid-cols-[minmax(0,1fr)] gap-6 lg:grid-cols-[minmax(0,1fr)_20rem]">
        <div className="flex min-w-0 flex-col gap-6">
          <Card title="Deals">
            {deals.data?.items.length ? (
              <ul className="divide-y divide-stone-100">
                {deals.data.items.map((deal) => (
                  <li key={deal.id} className="flex items-center justify-between gap-3 py-2">
                    <Link to={`/deals/${deal.id}`} className="font-medium hover:text-ember-800">
                      {deal.title}
                    </Link>
                    <span className="flex items-center gap-2 text-sm tabular-nums">
                      <StatusBadge deal={deal} />
                      {formatMoney(deal.value_cents, me.workspace.currency)}
                    </span>
                  </li>
                ))}
              </ul>
            ) : (
              <EmptyState title="No deals yet" />
            )}
          </Card>
          <Card title="Activity">
            <ActivityComposer subject={{ company_id: c.id }} />
            <div className="mt-5">
              {activities.data ? (
                <Timeline activities={activities.data} showSubject />
              ) : (
                <Loading />
              )}
            </div>
          </Card>
        </div>
        <div className="flex flex-col gap-6">
          <Card
            title="People"
            action={
              <Button size="sm" variant="secondary" onClick={() => setDialog("contact")}>
                Add
              </Button>
            }
          >
            {contacts.data?.items.length ? (
              <ul className="flex flex-col gap-2 text-sm">
                {contacts.data.items.map((person) => (
                  <li key={person.id}>
                    <Link
                      to={`/contacts/${person.id}`}
                      className="font-medium hover:text-ember-800"
                    >
                      {person.full_name}
                    </Link>
                    {person.title ? (
                      <span className="text-stone-500"> · {person.title}</span>
                    ) : null}
                  </li>
                ))}
              </ul>
            ) : (
              <p className="text-sm text-stone-500">No contacts yet.</p>
            )}
          </Card>
          {c.notes ? (
            <Card title="Notes">
              <p className="text-sm whitespace-pre-line">{c.notes}</p>
            </Card>
          ) : null}
          {isAdmin(me) ? (
            <Button
              variant="ghost"
              className="self-start text-red-700"
              onClick={async () => {
                if (window.confirm(`Delete ${c.name}? Its people and deals stay.`)) {
                  await remove.mutateAsync(undefined);
                  navigate("/companies", { replace: true });
                }
              }}
            >
              Delete company
            </Button>
          ) : null}
        </div>
      </div>
      {dialog === "edit" ? <CompanyFormModal company={c} onClose={() => setDialog(null)} /> : null}
      {dialog === "contact" ? (
        <ContactFormModal company={{ id: c.id, name: c.name }} onClose={() => setDialog(null)} />
      ) : null}
    </>
  );
}
