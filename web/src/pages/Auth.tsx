import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent, type ReactNode } from "react";
import { Link, useLocation, useNavigate, useParams } from "react-router";

import { ApiError, api } from "../api/client";
import type { Me } from "../api/types";
import { Logo } from "../components/Layout";
import { Button, ErrorBanner, Field, inputClass, Loading } from "../components/ui";

const CURRENCIES = ["MYR", "SGD", "USD", "EUR", "GBP", "AUD", "IDR", "PHP", "THB", "INR"];

function AuthShell({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div className="flex min-h-screen items-start justify-center bg-gradient-to-b from-ember-50 to-stone-50 px-4 py-12 sm:items-center">
      <div className="w-full max-w-md">
        <Logo className="mb-6 text-xl" />
        <div className="rounded-2xl bg-white p-6 shadow-sm ring-1 ring-stone-200">
          <h1 className="mb-4 text-xl font-semibold">{title}</h1>
          {children}
        </div>
      </div>
    </div>
  );
}

function useSignedIn() {
  const client = useQueryClient();
  const navigate = useNavigate();
  const location = useLocation();
  return (me: Me) => {
    client.clear();
    client.setQueryData(["me"], me);
    const from = (location.state as { from?: string } | null)?.from;
    navigate(from && from !== "/login" ? from : "/", { replace: true });
  };
}

function TextField({
  label,
  type = "text",
  value,
  onChange,
  error,
  autoComplete,
  hint,
}: {
  label: string;
  type?: string;
  value: string;
  onChange: (value: string) => void;
  error?: string;
  autoComplete?: string;
  hint?: string;
}) {
  return (
    <Field label={label} error={error} hint={hint}>
      {(id, describedBy) => (
        <input
          id={id}
          type={type}
          autoComplete={autoComplete}
          aria-describedby={describedBy}
          aria-invalid={Boolean(error)}
          className={inputClass}
          value={value}
          onChange={(event) => onChange(event.target.value)}
        />
      )}
    </Field>
  );
}

export function LoginPage() {
  const signedIn = useSignedIn();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      signedIn(await api.post<Me>("/auth/login", { email, password }));
    } catch (caught) {
      setError(caught);
    } finally {
      setBusy(false);
    }
  }

  return (
    <AuthShell title="Sign in">
      <form onSubmit={submit} className="flex flex-col gap-4" noValidate>
        <TextField
          label="Email"
          type="email"
          autoComplete="email"
          value={email}
          onChange={setEmail}
        />
        <TextField
          label="Password"
          type="password"
          autoComplete="current-password"
          value={password}
          onChange={setPassword}
        />
        <ErrorBanner error={error} />
        <Button type="submit" busy={busy}>
          Sign in
        </Button>
      </form>
      <p className="mt-4 text-sm text-stone-600">
        New here?{" "}
        <Link to="/register" className="font-medium text-ember-800 underline">
          Create a workspace
        </Link>
      </p>
      {import.meta.env.VITE_DEMO_HINT === "true" ? (
        <p className="mt-4 rounded-lg bg-stone-50 p-3 text-xs text-stone-600 ring-1 ring-stone-200">
          Demo: <code>aisha@brightline.example</code> (owner), <code>daniel@</code>,{" "}
          <code>mei@</code> or <code>raj@brightline.example</code>, password{" "}
          <code>keepwarm-demo</code>.
        </p>
      ) : null}
    </AuthShell>
  );
}

export function RegisterPage() {
  const signedIn = useSignedIn();
  const [values, setValues] = useState({
    workspace_name: "",
    name: "",
    email: "",
    password: "",
    timezone: Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC",
    currency: "MYR",
  });
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);
  const fieldErrors = error instanceof ApiError ? error.fieldErrors : {};
  const set = (key: keyof typeof values) => (value: string) =>
    setValues((current) => ({ ...current, [key]: value }));

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      signedIn(await api.post<Me>("/auth/register", values));
    } catch (caught) {
      setError(caught);
    } finally {
      setBusy(false);
    }
  }

  return (
    <AuthShell title="Create your workspace">
      <form onSubmit={submit} className="flex flex-col gap-4" noValidate>
        <TextField
          label="Business name"
          value={values.workspace_name}
          onChange={set("workspace_name")}
          error={fieldErrors.workspace_name}
        />
        <TextField
          label="Your name"
          value={values.name}
          onChange={set("name")}
          error={fieldErrors.name}
        />
        <TextField
          label="Email"
          type="email"
          autoComplete="email"
          value={values.email}
          onChange={set("email")}
          error={fieldErrors.email}
        />
        <TextField
          label="Password"
          type="password"
          autoComplete="new-password"
          value={values.password}
          onChange={set("password")}
          error={fieldErrors.password}
          hint="At least 10 characters"
        />
        <div className="grid grid-cols-2 gap-3">
          <TextField
            label="Time zone"
            value={values.timezone}
            onChange={set("timezone")}
            error={fieldErrors.timezone}
          />
          <Field label="Currency">
            {(id) => (
              <select
                id={id}
                className={inputClass}
                value={values.currency}
                onChange={(event) => set("currency")(event.target.value)}
              >
                {CURRENCIES.map((c) => (
                  <option key={c}>{c}</option>
                ))}
              </select>
            )}
          </Field>
        </div>
        <ErrorBanner error={error} />
        <Button type="submit" busy={busy}>
          Create workspace
        </Button>
      </form>
      <p className="mt-4 text-sm text-stone-600">
        Already have an account?{" "}
        <Link to="/login" className="font-medium text-ember-800 underline">
          Sign in
        </Link>
      </p>
    </AuthShell>
  );
}

export function JoinPage() {
  const { token = "" } = useParams();
  const signedIn = useSignedIn();
  const preview = useQuery({
    queryKey: ["invite", token],
    queryFn: () =>
      api.get<{ email: string; role: string; workspace_name: string }>(`/auth/invites/${token}`),
    retry: false,
  });
  const [name, setName] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);
  const fieldErrors = error instanceof ApiError ? error.fieldErrors : {};

  if (preview.isPending) return <Loading />;
  if (preview.error) {
    return (
      <AuthShell title="Invite not found">
        <p className="text-sm text-stone-600">
          This invite link has expired, was revoked or has already been used. Ask a teammate for a
          new one.
        </p>
      </AuthShell>
    );
  }
  return (
    <AuthShell title={`Join ${preview.data.workspace_name}`}>
      <p className="mb-4 text-sm text-stone-600">
        You&apos;re joining as <strong>{preview.data.email}</strong> ({preview.data.role}).
      </p>
      <form
        className="flex flex-col gap-4"
        noValidate
        onSubmit={async (event) => {
          event.preventDefault();
          setBusy(true);
          setError(null);
          try {
            signedIn(await api.post<Me>("/auth/join", { token, name, password }));
          } catch (caught) {
            setError(caught);
          } finally {
            setBusy(false);
          }
        }}
      >
        <TextField label="Your name" value={name} onChange={setName} error={fieldErrors.name} />
        <TextField
          label="Choose a password"
          type="password"
          autoComplete="new-password"
          value={password}
          onChange={setPassword}
          error={fieldErrors.password}
          hint="At least 10 characters"
        />
        <ErrorBanner error={error} />
        <Button type="submit" busy={busy}>
          Join workspace
        </Button>
      </form>
    </AuthShell>
  );
}
