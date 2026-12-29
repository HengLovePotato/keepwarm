import { useState } from "react";

import { ApiError, api } from "../api/client";
import { useAction, useInvites, useStages, useUsers, useWorkspace } from "../api/hooks";
import type { InviteCreatedOut, Stage, User, Workspace } from "../api/types";
import {
  Badge,
  Button,
  Card,
  ErrorBanner,
  Field,
  inputClass,
  Loading,
  Modal,
  PageHeader,
} from "../components/ui";
import { isAdmin, useSession } from "../lib/session";

function WorkspaceCard({ workspace, editable }: { workspace: Workspace; editable: boolean }) {
  const [values, setValues] = useState({
    name: workspace.name,
    timezone: workspace.timezone,
    currency: workspace.currency,
  });
  const save = useAction(() => api.patch("/workspace", values));
  const errors = save.error instanceof ApiError ? save.error.fieldErrors : {};
  return (
    <Card title="Workspace">
      <form
        className="grid gap-3 sm:grid-cols-[2fr_1.4fr_1fr] sm:items-end"
        onSubmit={(event) => {
          event.preventDefault();
          save.mutate(undefined);
        }}
      >
        {(["name", "timezone", "currency"] as const).map((key) => (
          <Field
            key={key}
            label={key === "name" ? "Name" : key === "timezone" ? "Time zone" : "Currency"}
            error={errors[key]}
          >
            {(id) => (
              <input
                id={id}
                disabled={!editable}
                className={inputClass}
                value={values[key]}
                onChange={(event) => setValues({ ...values, [key]: event.target.value })}
              />
            )}
          </Field>
        ))}
        {editable ? (
          <div className="sm:col-span-3">
            <Button type="submit" busy={save.isPending}>
              Save workspace
            </Button>
            {save.isSuccess ? <span className="ml-3 text-sm text-emerald-700">Saved</span> : null}
          </div>
        ) : null}
        <div className="sm:col-span-3">
          <ErrorBanner error={save.error && !Object.keys(errors).length ? save.error : null} />
        </div>
      </form>
    </Card>
  );
}

function StageRow({
  stage,
  index,
  count,
  editable,
  onMove,
}: {
  stage: Stage;
  index: number;
  count: number;
  editable: boolean;
  onMove: (from: number, to: number) => void;
}) {
  const [values, setValues] = useState({
    name: stage.name,
    probability: String(stage.probability),
    rot_days: String(stage.rot_days),
  });
  const save = useAction(() =>
    api.patch(`/stages/${stage.id}`, {
      name: values.name,
      probability: Number(values.probability),
      rot_days: Number(values.rot_days),
    }),
  );
  const remove = useAction(() => api.del(`/stages/${stage.id}`));
  const dirty =
    values.name !== stage.name ||
    values.probability !== String(stage.probability) ||
    values.rot_days !== String(stage.rot_days);
  return (
    <li className="py-2">
      <div className="grid grid-cols-[1fr_5rem_5rem] gap-2 sm:grid-cols-[1fr_6rem_6rem_auto]">
        <input
          aria-label={`Stage ${index + 1} name`}
          className={inputClass}
          disabled={!editable}
          value={values.name}
          onChange={(event) => setValues({ ...values, name: event.target.value })}
        />
        <input
          aria-label={`${stage.name} win probability (%)`}
          type="number"
          min={0}
          max={100}
          className={inputClass}
          disabled={!editable}
          value={values.probability}
          onChange={(event) => setValues({ ...values, probability: event.target.value })}
        />
        <input
          aria-label={`${stage.name} days before a deal goes cold`}
          type="number"
          min={1}
          max={365}
          className={inputClass}
          disabled={!editable}
          value={values.rot_days}
          onChange={(event) => setValues({ ...values, rot_days: event.target.value })}
        />
        {editable ? (
          <div className="col-span-3 flex flex-wrap gap-1 sm:col-span-1">
            <Button
              size="sm"
              variant="ghost"
              disabled={index === 0}
              onClick={() => onMove(index, index - 1)}
              aria-label={`Move ${stage.name} up`}
            >
              ↑
            </Button>
            <Button
              size="sm"
              variant="ghost"
              disabled={index === count - 1}
              onClick={() => onMove(index, index + 1)}
              aria-label={`Move ${stage.name} down`}
            >
              ↓
            </Button>
            {dirty ? (
              <Button size="sm" busy={save.isPending} onClick={() => save.mutate(undefined)}>
                Save
              </Button>
            ) : null}
            <Button
              size="sm"
              variant="ghost"
              className="text-red-700"
              busy={remove.isPending}
              onClick={() => remove.mutate(undefined)}
            >
              Delete
            </Button>
          </div>
        ) : null}
      </div>
      <p className="mt-1 text-xs text-stone-500">
        {stage.open_count} open · {stage.deal_count} deals in total
      </p>
      <ErrorBanner error={save.error ?? remove.error} />
    </li>
  );
}

function StagesCard({ editable }: { editable: boolean }) {
  const stages = useStages();
  const [adding, setAdding] = useState({ name: "", probability: "50", rot_days: "7" });
  const reorder = useAction((ids: number[]) => api.put("/stages/order", { ids }));
  const create = useAction(() =>
    api.post("/stages", {
      name: adding.name,
      probability: Number(adding.probability),
      rot_days: Number(adding.rot_days),
    }),
  );
  if (!stages.data) return <Loading />;
  const list = stages.data;
  const move = (from: number, to: number) => {
    const ids = list.map((s) => s.id);
    const [picked] = ids.splice(from, 1);
    if (picked !== undefined) ids.splice(to, 0, picked);
    reorder.mutate(ids);
  };
  return (
    <Card title="Pipeline stages">
      <p className="mb-2 text-sm text-stone-500">
        Name · win probability (%) · days without activity before a deal in this stage goes cold.
      </p>
      <ul className="divide-y divide-stone-100">
        {list.map((stage, index) => (
          <StageRow
            key={`${stage.id}-${stage.name}-${stage.probability}-${stage.rot_days}`}
            stage={stage}
            index={index}
            count={list.length}
            editable={editable}
            onMove={move}
          />
        ))}
      </ul>
      <ErrorBanner error={reorder.error} />
      {editable ? (
        <form
          className="mt-3 grid grid-cols-[1fr_5rem_5rem] gap-2 border-t border-stone-100 pt-3 sm:grid-cols-[1fr_6rem_6rem_auto]"
          onSubmit={async (event) => {
            event.preventDefault();
            await create.mutateAsync(undefined);
            setAdding({ name: "", probability: "50", rot_days: "7" });
          }}
        >
          <input
            aria-label="New stage name"
            placeholder="New stage"
            className={inputClass}
            value={adding.name}
            onChange={(event) => setAdding({ ...adding, name: event.target.value })}
          />
          <input
            aria-label="New stage probability"
            type="number"
            className={inputClass}
            value={adding.probability}
            onChange={(event) => setAdding({ ...adding, probability: event.target.value })}
          />
          <input
            aria-label="New stage days before cold"
            type="number"
            className={inputClass}
            value={adding.rot_days}
            onChange={(event) => setAdding({ ...adding, rot_days: event.target.value })}
          />
          <Button type="submit" busy={create.isPending} disabled={!adding.name.trim()}>
            Add stage
          </Button>
          <div className="col-span-3 sm:col-span-4">
            <ErrorBanner error={create.error} />
          </div>
        </form>
      ) : null}
    </Card>
  );
}

function DeactivateDialog({
  user,
  users,
  onClose,
}: {
  user: User;
  users: User[];
  onClose: () => void;
}) {
  const heirs = users.filter((u) => u.active && u.id !== user.id);
  const [heir, setHeir] = useState<number>(heirs[0]?.id ?? 0);
  const deactivate = useAction(() =>
    api.post(`/users/${user.id}/deactivate`, { reassign_to: heir || null }),
  );
  return (
    <Modal title={`Deactivate ${user.name}`} onClose={onClose}>
      <form
        className="flex flex-col gap-4"
        onSubmit={async (event) => {
          event.preventDefault();
          await deactivate.mutateAsync(undefined);
          onClose();
        }}
      >
        <p className="text-sm text-stone-600">
          They&apos;ll be signed out everywhere and taken out of the lead rotation. Their open deals
          and tasks move to:
        </p>
        <Field label="Hand over to">
          {(id) => (
            <select
              id={id}
              className={inputClass}
              value={heir}
              onChange={(event) => setHeir(Number(event.target.value))}
            >
              {heirs.map((u) => (
                <option key={u.id} value={u.id}>
                  {u.name}
                </option>
              ))}
            </select>
          )}
        </Field>
        <ErrorBanner error={deactivate.error} />
        <div className="flex justify-end gap-2">
          <Button variant="secondary" onClick={onClose}>
            Cancel
          </Button>
          <Button type="submit" variant="danger" busy={deactivate.isPending}>
            Deactivate
          </Button>
        </div>
      </form>
    </Modal>
  );
}

function TeamCard() {
  const me = useSession();
  const users = useUsers();
  const admin = isAdmin(me);
  const invites = useInvites(admin);
  const [email, setEmail] = useState("");
  const [role, setRole] = useState<"member" | "admin">("member");
  const [created, setCreated] = useState<InviteCreatedOut | null>(null);
  const [leaving, setLeaving] = useState<User | null>(null);
  const update = useAction(({ id, body }: { id: number; body: Record<string, unknown> }) =>
    api.patch(`/users/${id}`, body),
  );
  const reactivate = useAction((id: number) => api.post(`/users/${id}/reactivate`));
  const invite = useAction(() => api.post<InviteCreatedOut>("/invites", { email, role }));
  const revoke = useAction((id: number) => api.del(`/invites/${id}`));
  if (!users.data) return <Loading />;
  return (
    <Card title="Team">
      <ul className="divide-y divide-stone-100">
        {users.data.map((u) => {
          const canRotate =
            u.id === me.user.id || (admin && (u.role !== "owner" || me.user.role === "owner"));
          return (
            <li key={u.id} className="flex flex-wrap items-center justify-between gap-3 py-2.5">
              <div className="min-w-0">
                <p className={`font-medium ${u.active ? "" : "text-stone-400 line-through"}`}>
                  {u.name}{" "}
                  {u.id === me.user.id ? (
                    <span className="text-xs text-stone-500">(you)</span>
                  ) : null}
                </p>
                <p className="truncate text-xs text-stone-500">{u.email}</p>
              </div>
              <div className="flex flex-wrap items-center gap-2 text-sm">
                {me.user.role === "owner" && u.active ? (
                  <select
                    aria-label={`Role for ${u.name}`}
                    className="rounded-md border-0 bg-white px-2 py-1 text-sm ring-1 ring-stone-300"
                    value={u.role}
                    onChange={(event) =>
                      update.mutate({ id: u.id, body: { role: event.target.value } })
                    }
                  >
                    <option value="owner">Owner</option>
                    <option value="admin">Admin</option>
                    <option value="member">Member</option>
                  </select>
                ) : (
                  <Badge>{u.role}</Badge>
                )}
                {u.active ? (
                  <label className="inline-flex items-center gap-1.5 text-xs text-stone-600">
                    <input
                      type="checkbox"
                      className="accent-ember-700"
                      checked={u.in_lead_rotation}
                      disabled={!canRotate}
                      onChange={(event) =>
                        update.mutate({
                          id: u.id,
                          body: { in_lead_rotation: event.target.checked },
                        })
                      }
                    />
                    Gets web leads
                  </label>
                ) : null}
                {admin &&
                u.id !== me.user.id &&
                (u.role !== "owner" || me.user.role === "owner") ? (
                  u.active ? (
                    <Button
                      size="sm"
                      variant="ghost"
                      className="text-red-700"
                      onClick={() => setLeaving(u)}
                    >
                      Deactivate
                    </Button>
                  ) : (
                    <Button size="sm" variant="ghost" onClick={() => reactivate.mutate(u.id)}>
                      Reactivate
                    </Button>
                  )
                ) : null}
              </div>
            </li>
          );
        })}
      </ul>
      <ErrorBanner error={update.error ?? reactivate.error} />
      {admin ? (
        <div className="mt-4 border-t border-stone-100 pt-4">
          <h3 className="mb-2 text-sm font-semibold">Invite a teammate</h3>
          <form
            className="grid gap-2 sm:grid-cols-[1fr_8rem_auto]"
            onSubmit={async (event) => {
              event.preventDefault();
              setCreated(await invite.mutateAsync(undefined));
              setEmail("");
            }}
          >
            <input
              aria-label="Teammate's email"
              type="email"
              placeholder="teammate@example.com"
              className={inputClass}
              value={email}
              onChange={(event) => setEmail(event.target.value)}
            />
            <select
              aria-label="Role"
              className={inputClass}
              value={role}
              onChange={(event) => setRole(event.target.value as "member" | "admin")}
            >
              <option value="member">Member</option>
              {me.user.role === "owner" ? <option value="admin">Admin</option> : null}
            </select>
            <Button type="submit" busy={invite.isPending} disabled={!email.trim()}>
              Create link
            </Button>
          </form>
          <ErrorBanner error={invite.error} />
          {created ? (
            <div className="mt-3 rounded-lg bg-emerald-50 p-3 text-sm ring-1 ring-emerald-200">
              <p className="font-medium text-emerald-900">
                Send this link to {created.invite.email}:
              </p>
              <code className="mt-1 block break-all text-xs">{`${window.location.origin}${created.join_path}`}</code>
              <p className="mt-1 text-xs text-emerald-800">
                It&apos;s shown only once and works for 7 days.
              </p>
            </div>
          ) : null}
          {invites.data?.length ? (
            <ul className="mt-3 flex flex-col gap-1 text-sm">
              {invites.data.map((pending) => (
                <li key={pending.id} className="flex items-center justify-between gap-2">
                  <span>
                    {pending.email}{" "}
                    <span className="text-xs text-stone-500">({pending.role}, pending)</span>
                  </span>
                  <Button size="sm" variant="ghost" onClick={() => revoke.mutate(pending.id)}>
                    Revoke
                  </Button>
                </li>
              ))}
            </ul>
          ) : null}
        </div>
      ) : null}
      {leaving ? (
        <DeactivateDialog user={leaving} users={users.data} onClose={() => setLeaving(null)} />
      ) : null}
    </Card>
  );
}

function WebFormCard({ workspace, editable }: { workspace: Workspace; editable: boolean }) {
  const [intro, setIntro] = useState(workspace.form_intro ?? "");
  const save = useAction((body: Record<string, unknown>) => api.patch("/workspace", body));
  const url = `${window.location.origin}/f/${workspace.slug}`;
  return (
    <Card title="Web enquiry form">
      <p className="text-sm text-stone-600">
        Share this page or link it from your website. Each enquiry becomes a deal in your first
        stage with a &ldquo;reply&rdquo; next step due today, handed to the next teammate in the
        lead rotation. A returning contact&apos;s open deal is warmed up instead.
      </p>
      <p className="mt-2">
        <a
          href={url}
          target="_blank"
          rel="noreferrer"
          className="text-sm break-all text-ember-800 underline"
        >
          {url}
        </a>
      </p>
      {editable ? (
        <div className="mt-3 flex flex-col gap-3">
          <label className="inline-flex items-center gap-2 text-sm">
            <input
              type="checkbox"
              className="accent-ember-700"
              checked={workspace.form_enabled}
              onChange={(event) => save.mutate({ form_enabled: event.target.checked })}
            />
            Form is accepting enquiries
          </label>
          <Field label="Intro text">
            {(id) => (
              <textarea
                id={id}
                className={`${inputClass} min-h-16`}
                value={intro}
                onChange={(event) => setIntro(event.target.value)}
              />
            )}
          </Field>
          <div>
            <Button
              size="sm"
              busy={save.isPending}
              onClick={() => save.mutate({ form_intro: intro || null })}
            >
              Save intro
            </Button>
          </div>
          <ErrorBanner error={save.error} />
        </div>
      ) : null}
    </Card>
  );
}

export function SettingsPage() {
  const me = useSession();
  const workspace = useWorkspace();
  const admin = isAdmin(me);
  if (!workspace.data)
    return workspace.error ? <ErrorBanner error={workspace.error} /> : <Loading />;
  return (
    <>
      <PageHeader
        title="Settings"
        subtitle={admin ? undefined : "Only owners and admins can change these."}
      />
      <div className="grid gap-6 xl:grid-cols-2">
        <div className="flex flex-col gap-6">
          <WorkspaceCard
            key={`${workspace.data.name}-${workspace.data.timezone}`}
            workspace={workspace.data}
            editable={admin}
          />
          <StagesCard editable={admin} />
        </div>
        <div className="flex flex-col gap-6">
          <TeamCard />
          <WebFormCard workspace={workspace.data} editable={admin} />
        </div>
      </div>
    </>
  );
}
