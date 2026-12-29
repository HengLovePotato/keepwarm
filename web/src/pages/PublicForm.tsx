import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { useParams } from "react-router";

import { ApiError, api } from "../api/client";
import { Button, ErrorBanner, Field, inputClass, Loading } from "../components/ui";

interface FormInfo {
  workspace_name: string;
  intro: string | null;
}

/** The public enquiry form: no account needed. */
export function PublicFormPage() {
  const { slug = "" } = useParams();
  const info = useQuery({
    queryKey: ["public-form", slug],
    queryFn: () => api.get<FormInfo>(`/public/forms/${slug}`),
    retry: false,
  });
  const [values, setValues] = useState({
    name: "",
    email: "",
    company: "",
    phone: "",
    message: "",
  });
  const [website, setWebsite] = useState("");
  const [sent, setSent] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);
  const errors = error instanceof ApiError ? error.fieldErrors : {};

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await api.post(`/public/forms/${slug}/leads`, { ...values, website: website || null });
      setSent(true);
    } catch (caught) {
      setError(caught);
    } finally {
      setBusy(false);
    }
  }

  if (info.isPending) return <Loading />;
  if (info.error) {
    return (
      <main className="mx-auto max-w-lg px-4 py-16 text-center">
        <h1 className="text-xl font-semibold">This form isn&apos;t available</h1>
        <p className="mt-2 text-stone-600">
          It may have been switched off. Please contact the business directly.
        </p>
      </main>
    );
  }
  const text = (key: keyof typeof values, label: string, type = "text", autoComplete?: string) => (
    <Field label={label} error={errors[key]}>
      {(id, describedBy) => (
        <input
          id={id}
          type={type}
          autoComplete={autoComplete}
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
    <main className="min-h-screen bg-gradient-to-b from-ember-50 to-stone-50 px-4 py-12">
      <div className="mx-auto max-w-lg rounded-2xl bg-white p-6 shadow-sm ring-1 ring-stone-200">
        <h1 className="text-2xl font-semibold">{info.data.workspace_name}</h1>
        <p className="mt-1 text-stone-600">
          {info.data.intro ?? "Tell us what you need and we'll get back to you."}
        </p>
        {sent ? (
          <div
            role="status"
            className="mt-6 rounded-lg bg-emerald-50 p-4 text-emerald-900 ring-1 ring-emerald-200"
          >
            <p className="font-medium">Thanks, we&apos;ve got your message.</p>
            <p className="text-sm">Someone from the team will reply soon.</p>
          </div>
        ) : (
          <form onSubmit={submit} className="mt-6 flex flex-col gap-4" noValidate>
            {text("name", "Your name", "text", "name")}
            {text("email", "Email", "email", "email")}
            <div className="grid gap-4 sm:grid-cols-2">
              {text("company", "Company (optional)", "text", "organization")}
              {text("phone", "Phone (optional)", "tel", "tel")}
            </div>
            <Field label="How can we help?" error={errors.message}>
              {(id) => (
                <textarea
                  id={id}
                  className={`${inputClass} min-h-28`}
                  value={values.message}
                  onChange={(event) => setValues({ ...values, message: event.target.value })}
                />
              )}
            </Field>
            <div aria-hidden className="absolute -left-[9999px]">
              <label>
                Leave this empty
                <input
                  tabIndex={-1}
                  autoComplete="off"
                  value={website}
                  onChange={(event) => setWebsite(event.target.value)}
                />
              </label>
            </div>
            <ErrorBanner error={error && !Object.keys(errors).length ? error : null} />
            <Button type="submit" busy={busy}>
              Send enquiry
            </Button>
          </form>
        )}
      </div>
      <p className="mt-6 text-center text-xs text-stone-500">Powered by Keepwarm</p>
    </main>
  );
}
