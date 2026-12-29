import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router";

import { api } from "../api/client";
import {
  useAction,
  useActivities,
  useContact,
  useContacts,
  useDeals,
  useDuplicates,
  useTasks,
} from "../api/hooks";
import type { Contact, Duplicate } from "../api/types";
import { ActivityComposer, Timeline } from "../components/activity";
import { StatusBadge } from "../components/deal";
import { ContactFormModal } from "../components/forms";
import { TaskRow } from "../components/tasks";
import {
  Badge,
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

export function ContactsPage() {
  const [search, setSearch] = useState("");
  const [q, setQ] = useState("");
  const [creating, setCreating] = useState(false);
  const navigate = useNavigate();
  const contacts = useContacts({ q, limit: 100 });
  const duplicates = useDuplicates();
  return (
    <>
      <PageHeader
        title="Contacts"
        actions={
          <>
            {duplicates.data?.length ? (
              <Link
                to="/contacts/duplicates"
                className="rounded-lg px-3.5 py-2 text-sm font-medium text-amber-900 ring-1 ring-amber-300 hover:bg-amber-50"
              >
                Possible duplicates ({duplicates.data.length})
              </Link>
            ) : null}
            <Button onClick={() => setCreating(true)}>New contact</Button>
          </>
        }
      />
      <form
        role="search"
        className="mb-4 max-w-sm"
        onSubmit={(event) => {
          event.preventDefault();
          setQ(search);
        }}
      >
        <label htmlFor="contact-search" className="sr-only">
          Search contacts
        </label>
        <input
          id="contact-search"
          type="search"
          className={inputClass}
          placeholder="Name, email, phone or company"
          value={search}
          onChange={(event) => setSearch(event.target.value)}
        />
      </form>
      {contacts.isPending ? (
        <Loading />
      ) : contacts.error ? (
        <ErrorBanner error={contacts.error} />
      ) : contacts.data.items.length === 0 ? (
        <EmptyState title="No contacts found" />
      ) : (
        <Card className="overflow-x-auto p-0">
          <table className="w-full min-w-[40rem] text-left text-sm">
            <thead className="border-b border-stone-200 text-xs text-stone-500 uppercase">
              <tr>
                <th className="px-4 py-2 font-medium">Name</th>
                <th className="px-4 py-2 font-medium">Company</th>
                <th className="px-4 py-2 font-medium">Email</th>
                <th className="px-4 py-2 font-medium">Phone</th>
                <th className="px-4 py-2 text-right font-medium">Open deals</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-stone-100">
              {contacts.data.items.map((c) => (
                <tr key={c.id} className="hover:bg-stone-50">
                  <td className="px-4 py-2.5">
                    <Link to={`/contacts/${c.id}`} className="font-medium hover:text-ember-800">
                      {c.full_name}
                    </Link>
                    {c.title ? <p className="text-xs text-stone-500">{c.title}</p> : null}
                  </td>
                  <td className="px-4 py-2.5 text-stone-600">{c.company?.name ?? "–"}</td>
                  <td className="px-4 py-2.5 text-stone-600">{c.email ?? "–"}</td>
                  <td className="px-4 py-2.5 whitespace-nowrap text-stone-600">{c.phone ?? "–"}</td>
                  <td className="px-4 py-2.5 text-right tabular-nums">{c.open_deal_count}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}
      {creating ? (
        <ContactFormModal
          onClose={() => setCreating(false)}
          onSaved={(contact) => navigate(`/contacts/${contact.id}`)}
        />
      ) : null}
    </>
  );
}

export function ContactPage() {
  const id = Number(useParams().id);
  const me = useSession();
  const navigate = useNavigate();
  const contact = useContact(id);
  const deals = useDeals({ contact_id: id, limit: 50 });
  const activities = useActivities({ contact_id: id });
  const tasks = useTasks({ contact_id: id, scope: "all" });
  const [editing, setEditing] = useState(false);
  const remove = useAction(() => api.del(`/contacts/${id}`));
  if (contact.isPending) return <Loading />;
  if (contact.error) return <ErrorBanner error={contact.error} />;
  const c = contact.data;
  return (
    <>
      <nav className="mb-2 text-sm text-stone-500">
        <Link to="/contacts" className="hover:text-ember-800">
          Contacts
        </Link>{" "}
        / {c.full_name}
      </nav>
      <PageHeader
        title={c.full_name}
        subtitle={[c.title, c.company?.name].filter(Boolean).join(" at ")}
        actions={
          <>
            <Link
              to={`/deals/new`}
              state={{ contact: { id: c.id, name: c.full_name } }}
              className="rounded-lg px-3.5 py-2 text-sm font-medium ring-1 ring-stone-300 hover:bg-stone-100"
            >
              New deal
            </Link>
            <Button variant="secondary" onClick={() => setEditing(true)}>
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
            <ActivityComposer subject={{ contact_id: c.id, company_id: c.company?.id }} />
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
          <Card title="Details">
            <dl className="grid grid-cols-[5rem_1fr] gap-x-3 gap-y-2 text-sm">
              <dt className="text-stone-500">Email</dt>
              <dd className="break-all">
                {c.email ? (
                  <a className="text-ember-800 hover:underline" href={`mailto:${c.email}`}>
                    {c.email}
                  </a>
                ) : (
                  "–"
                )}
              </dd>
              <dt className="text-stone-500">Phone</dt>
              <dd>
                {c.phone ? (
                  <a className="text-ember-800 hover:underline" href={`tel:${c.phone}`}>
                    {c.phone}
                  </a>
                ) : (
                  "–"
                )}
              </dd>
              <dt className="text-stone-500">Company</dt>
              <dd>
                {c.company ? (
                  <Link
                    className="text-ember-800 hover:underline"
                    to={`/companies/${c.company.id}`}
                  >
                    {c.company.name}
                  </Link>
                ) : (
                  "–"
                )}
              </dd>
              <dt className="text-stone-500">Owner</dt>
              <dd>{c.owner?.name ?? "–"}</dd>
            </dl>
            {c.notes ? (
              <p className="mt-3 text-sm whitespace-pre-line text-stone-700">{c.notes}</p>
            ) : null}
          </Card>
          <Card title="Tasks">
            {tasks.data?.length ? (
              <ul className="divide-y divide-stone-100">
                {tasks.data.map((task) => (
                  <TaskRow key={task.id} task={task} />
                ))}
              </ul>
            ) : (
              <p className="text-sm text-stone-500">No open tasks.</p>
            )}
          </Card>
          {isAdmin(me) ? (
            <Button
              variant="ghost"
              className="self-start text-red-700"
              onClick={async () => {
                if (window.confirm(`Delete ${c.full_name}? Their deals stay.`)) {
                  await remove.mutateAsync(undefined);
                  navigate("/contacts", { replace: true });
                }
              }}
            >
              Delete contact
            </Button>
          ) : null}
        </div>
      </div>
      {editing ? <ContactFormModal contact={c} onClose={() => setEditing(false)} /> : null}
    </>
  );
}

const REASON_TEXT = {
  same_phone: "Same phone",
  same_email: "Same email",
  same_name: "Same name",
} as const;

function ContactSummary({ contact }: { contact: Contact }) {
  return (
    <div className="min-w-0 flex-1 rounded-lg bg-stone-50 p-3 text-sm ring-1 ring-stone-200">
      <p className="font-medium">{contact.full_name}</p>
      <p className="truncate text-stone-600">{contact.email ?? "no email"}</p>
      <p className="text-stone-600">{contact.phone ?? "no phone"}</p>
      <p className="text-stone-600">{contact.company?.name ?? "no company"}</p>
      <p className="mt-1 text-xs text-stone-500">
        {contact.open_deal_count} open {contact.open_deal_count === 1 ? "deal" : "deals"}
      </p>
    </div>
  );
}

function DuplicatePair({ pair, canMerge }: { pair: Duplicate; canMerge: boolean }) {
  const merge = useAction(({ keep, fold }: { keep: number; fold: number }) =>
    api.post(`/contacts/${keep}/merge`, { other_id: fold }),
  );
  return (
    <Card>
      <div className="mb-3 flex flex-wrap gap-1">
        {pair.reasons.map((reason) => (
          <Badge key={reason} tone="amber">
            {REASON_TEXT[reason]}
          </Badge>
        ))}
      </div>
      <div className="flex flex-col gap-3 sm:flex-row">
        <ContactSummary contact={pair.first} />
        <ContactSummary contact={pair.second} />
      </div>
      <ErrorBanner error={merge.error} />
      {canMerge ? (
        <div className="mt-3 flex flex-wrap gap-2">
          <Button
            variant="secondary"
            size="sm"
            busy={merge.isPending}
            onClick={() => merge.mutate({ keep: pair.first.id, fold: pair.second.id })}
          >
            Keep {pair.first.full_name} (left)
          </Button>
          <Button
            variant="secondary"
            size="sm"
            busy={merge.isPending}
            onClick={() => merge.mutate({ keep: pair.second.id, fold: pair.first.id })}
          >
            Keep right
          </Button>
        </div>
      ) : (
        <p className="mt-3 text-xs text-stone-500">Ask an admin to merge these.</p>
      )}
    </Card>
  );
}

export function DuplicatesPage() {
  const me = useSession();
  const duplicates = useDuplicates();
  return (
    <>
      <PageHeader
        title="Possible duplicates"
        subtitle="Merging keeps one contact, moves deals, activities and tasks to it and fills in its blanks from the other."
      />
      {duplicates.isPending ? (
        <Loading />
      ) : duplicates.error ? (
        <ErrorBanner error={duplicates.error} />
      ) : duplicates.data.length === 0 ? (
        <EmptyState title="No duplicates found">Your contact list is tidy.</EmptyState>
      ) : (
        <div className="flex flex-col gap-4">
          {duplicates.data.map((pair) => (
            <DuplicatePair
              key={`${pair.first.id}-${pair.second.id}`}
              pair={pair}
              canMerge={isAdmin(me)}
            />
          ))}
        </div>
      )}
    </>
  );
}
