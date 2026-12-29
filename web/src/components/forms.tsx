import { useState, type FormEvent } from "react";

import { ApiError, api } from "../api/client";
import { useAction, useStages, useUsers } from "../api/hooks";
import type { Company, Contact, Deal, NextStepInput, Ref } from "../api/types";
import { addDays, centsToInput, parseMoney, SOURCES } from "../lib/format";
import { useSession } from "../lib/session";
import { CompanyPicker, ContactPicker } from "./pickers";
import { NextStepFields } from "./tasks";
import { Button, ErrorBanner, Field, inputClass, Modal } from "./ui";

function errorsOf(error: unknown): Record<string, string> {
  return error instanceof ApiError ? error.fieldErrors : {};
}

export interface DealFormValues {
  title: string;
  value: string;
  stage_id: number | null;
  owner_id: number;
  contact: Ref | null;
  company: Ref | null;
  expected_close_date: string;
  source: string;
  next_step: NextStepInput;
}

/** Create a deal (with its first next step) or edit an existing one. */
export function DealForm({
  deal,
  initial,
  onSaved,
  onCancel,
}: {
  deal?: Deal;
  initial?: Partial<DealFormValues>;
  onSaved: (deal: Deal) => void;
  onCancel?: () => void;
}) {
  const { user, today, workspace } = useSession();
  const stages = useStages();
  const users = useUsers();
  const [values, setValues] = useState<DealFormValues>(() => ({
    title: deal?.title ?? "",
    value: deal ? centsToInput(deal.value_cents) : "",
    stage_id: deal?.stage.id ?? null,
    owner_id: deal?.owner.id ?? user.id,
    contact: deal?.contact ?? null,
    company: deal?.company ?? null,
    expected_close_date: deal?.expected_close_date ?? "",
    source: deal?.source ?? "manual",
    next_step: { title: "", due_date: addDays(today, 2) },
    ...initial,
  }));
  const [moneyError, setMoneyError] = useState<string | undefined>();
  const save = useAction(async (body: Record<string, unknown>) =>
    deal ? api.patch<Deal>(`/deals/${deal.id}`, body) : api.post<Deal>("/deals", body),
  );
  const errors = errorsOf(save.error);
  const set = <K extends keyof DealFormValues>(key: K, value: DealFormValues[K]) =>
    setValues((current) => ({ ...current, [key]: value }));

  async function submit(event: FormEvent) {
    event.preventDefault();
    const cents = parseMoney(values.value);
    if (cents === null) {
      setMoneyError("Enter an amount like 1250 or 1,250.50");
      return;
    }
    setMoneyError(undefined);
    const body: Record<string, unknown> = {
      title: values.title,
      value_cents: cents,
      owner_id: values.owner_id,
      contact_id: values.contact?.id ?? null,
      company_id: values.company?.id ?? null,
      expected_close_date: values.expected_close_date || null,
      source: values.source,
    };
    if (!deal) {
      if (values.stage_id) body.stage_id = values.stage_id;
      if (values.next_step.title.trim()) body.next_step = values.next_step;
    }
    const saved = await save.mutateAsync(body);
    onSaved(saved);
  }

  const activeUsers = (users.data ?? []).filter((u) => u.active || u.id === values.owner_id);
  return (
    <form onSubmit={submit} className="flex flex-col gap-4" noValidate>
      <Field label="Deal name" error={errors.title}>
        {(id, describedBy) => (
          <input
            id={id}
            aria-describedby={describedBy}
            aria-invalid={Boolean(errors.title)}
            className={inputClass}
            value={values.title}
            onChange={(event) => set("title", event.target.value)}
            placeholder="e.g. Shopfront lightbox"
            required
          />
        )}
      </Field>
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label={`Value (${workspace.currency})`} error={moneyError ?? errors.value_cents}>
          {(id, describedBy) => (
            <input
              id={id}
              inputMode="decimal"
              aria-describedby={describedBy}
              className={inputClass}
              value={values.value}
              onChange={(event) => set("value", event.target.value)}
              placeholder="0"
            />
          )}
        </Field>
        <Field label="Expected close" error={errors.expected_close_date}>
          {(id, describedBy) => (
            <input
              id={id}
              type="date"
              aria-describedby={describedBy}
              className={inputClass}
              value={values.expected_close_date}
              onChange={(event) => set("expected_close_date", event.target.value)}
            />
          )}
        </Field>
      </div>
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label="Contact" error={errors.contact_id}>
          {(id, describedBy) => (
            <ContactPicker
              id={id}
              describedBy={describedBy}
              value={values.contact}
              onChange={(value) => set("contact", value)}
            />
          )}
        </Field>
        <Field
          label="Company"
          error={errors.company_id}
          hint="Taken from the contact if left empty"
        >
          {(id, describedBy) => (
            <CompanyPicker
              id={id}
              describedBy={describedBy}
              value={values.company}
              onChange={(value) => set("company", value)}
            />
          )}
        </Field>
      </div>
      <div className="grid gap-4 sm:grid-cols-3">
        {!deal ? (
          <Field label="Stage" error={errors.stage_id}>
            {(id) => (
              <select
                id={id}
                className={inputClass}
                value={values.stage_id ?? ""}
                onChange={(event) =>
                  set("stage_id", event.target.value ? Number(event.target.value) : null)
                }
              >
                {(stages.data ?? []).map((stage) => (
                  <option key={stage.id} value={stage.id}>
                    {stage.name} ({stage.probability}%)
                  </option>
                ))}
              </select>
            )}
          </Field>
        ) : null}
        <Field label="Owner" error={errors.owner_id}>
          {(id) => (
            <select
              id={id}
              className={inputClass}
              value={values.owner_id}
              onChange={(event) => set("owner_id", Number(event.target.value))}
            >
              {activeUsers.map((u) => (
                <option key={u.id} value={u.id}>
                  {u.name}
                </option>
              ))}
            </select>
          )}
        </Field>
        <Field label="Source" error={errors.source}>
          {(id) => (
            <select
              id={id}
              className={inputClass}
              value={values.source}
              onChange={(event) => set("source", event.target.value)}
            >
              {SOURCES.map((s) => (
                <option key={s.value} value={s.value}>
                  {s.label}
                </option>
              ))}
            </select>
          )}
        </Field>
      </div>
      {!deal ? (
        <fieldset className="rounded-xl bg-ember-50/60 p-3 ring-1 ring-ember-100">
          <legend className="px-1 text-sm font-medium text-ember-900">
            First next step (recommended)
          </legend>
          <NextStepFields
            value={values.next_step}
            onChange={(value) => set("next_step", value)}
            errors={errors}
          />
        </fieldset>
      ) : null}
      <ErrorBanner error={save.error} />
      <div className="flex justify-end gap-2">
        {onCancel ? (
          <Button variant="secondary" onClick={onCancel}>
            Cancel
          </Button>
        ) : null}
        <Button type="submit" busy={save.isPending}>
          {deal ? "Save changes" : "Create deal"}
        </Button>
      </div>
    </form>
  );
}

export function ContactFormModal({
  contact,
  company,
  onClose,
  onSaved,
}: {
  contact?: Contact;
  company?: Ref | null;
  onClose: () => void;
  onSaved?: (contact: Contact) => void;
}) {
  const [values, setValues] = useState({
    first_name: contact?.first_name ?? "",
    last_name: contact?.last_name ?? "",
    email: contact?.email ?? "",
    phone: contact?.phone ?? "",
    title: contact?.title ?? "",
    notes: contact?.notes ?? "",
  });
  const [employer, setEmployer] = useState<Ref | null>(contact?.company ?? company ?? null);
  const save = useAction((body: Record<string, unknown>) =>
    contact
      ? api.patch<Contact>(`/contacts/${contact.id}`, body)
      : api.post<Contact>("/contacts", body),
  );
  const errors = errorsOf(save.error);
  const text = (key: keyof typeof values, label: string, type = "text") => (
    <Field label={label} error={errors[key]}>
      {(id, describedBy) => (
        <input
          id={id}
          type={type}
          aria-describedby={describedBy}
          aria-invalid={Boolean(errors[key])}
          className={inputClass}
          value={values[key]}
          onChange={(event) => setValues({ ...values, [key]: event.target.value })}
        />
      )}
    </Field>
  );
  return (
    <Modal title={contact ? "Edit contact" : "New contact"} onClose={onClose}>
      <form
        className="flex flex-col gap-3"
        noValidate
        onSubmit={async (event) => {
          event.preventDefault();
          const saved = await save.mutateAsync({
            ...values,
            company_id: employer?.id ?? null,
          });
          onSaved?.(saved);
          onClose();
        }}
      >
        <div className="grid gap-3 sm:grid-cols-2">
          {text("first_name", "First name")}
          {text("last_name", "Last name")}
          {text("email", "Email", "email")}
          {text("phone", "Phone", "tel")}
          {text("title", "Job title")}
          <Field label="Company" error={errors.company_id}>
            {(id) => <CompanyPicker id={id} value={employer} onChange={setEmployer} />}
          </Field>
        </div>
        <Field label="Notes" error={errors.notes}>
          {(id) => (
            <textarea
              id={id}
              className={`${inputClass} min-h-16`}
              value={values.notes}
              onChange={(event) => setValues({ ...values, notes: event.target.value })}
            />
          )}
        </Field>
        <ErrorBanner error={save.error} />
        <div className="flex justify-end gap-2">
          <Button variant="secondary" onClick={onClose}>
            Cancel
          </Button>
          <Button type="submit" busy={save.isPending}>
            {contact ? "Save" : "Add contact"}
          </Button>
        </div>
      </form>
    </Modal>
  );
}

export function CompanyFormModal({
  company,
  onClose,
  onSaved,
}: {
  company?: Company;
  onClose: () => void;
  onSaved?: (company: Company) => void;
}) {
  const [values, setValues] = useState({
    name: company?.name ?? "",
    domain: company?.domain ?? "",
    phone: company?.phone ?? "",
    notes: company?.notes ?? "",
  });
  const save = useAction((body: Record<string, unknown>) =>
    company
      ? api.patch<Company>(`/companies/${company.id}`, body)
      : api.post<Company>("/companies", body),
  );
  const errors = errorsOf(save.error);
  return (
    <Modal title={company ? "Edit company" : "New company"} onClose={onClose}>
      <form
        className="flex flex-col gap-3"
        noValidate
        onSubmit={async (event) => {
          event.preventDefault();
          const saved = await save.mutateAsync(values);
          onSaved?.(saved);
          onClose();
        }}
      >
        {(["name", "domain", "phone"] as const).map((key) => (
          <Field
            key={key}
            label={key === "name" ? "Name" : key === "domain" ? "Website" : "Phone"}
            error={errors[key]}
            hint={key === "domain" ? "e.g. example.com" : undefined}
          >
            {(id, describedBy) => (
              <input
                id={id}
                aria-describedby={describedBy}
                aria-invalid={Boolean(errors[key])}
                className={inputClass}
                value={values[key]}
                onChange={(event) => setValues({ ...values, [key]: event.target.value })}
              />
            )}
          </Field>
        ))}
        <Field label="Notes">
          {(id) => (
            <textarea
              id={id}
              className={`${inputClass} min-h-16`}
              value={values.notes}
              onChange={(event) => setValues({ ...values, notes: event.target.value })}
            />
          )}
        </Field>
        <ErrorBanner error={save.error} />
        <div className="flex justify-end gap-2">
          <Button variant="secondary" onClick={onClose}>
            Cancel
          </Button>
          <Button type="submit" busy={save.isPending}>
            {company ? "Save" : "Add company"}
          </Button>
        </div>
      </form>
    </Modal>
  );
}
