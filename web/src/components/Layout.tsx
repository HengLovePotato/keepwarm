import { useState } from "react";
import { NavLink, Outlet, useNavigate } from "react-router";
import { useQueryClient } from "@tanstack/react-query";

import { api } from "../api/client";
import { useSession } from "../lib/session";
import { Avatar } from "./ui";

const NAV = [
  { to: "/", label: "Today", end: true },
  { to: "/pipeline", label: "Pipeline" },
  { to: "/deals", label: "Deals" },
  { to: "/tasks", label: "Tasks" },
  { to: "/contacts", label: "Contacts" },
  { to: "/companies", label: "Companies" },
  { to: "/reports", label: "Reports" },
  { to: "/settings", label: "Settings" },
];

export function Logo({ className = "" }: { className?: string }) {
  return (
    <span className={`inline-flex items-center gap-2 font-semibold tracking-tight ${className}`}>
      <svg aria-hidden viewBox="0 0 32 32" className="h-7 w-7">
        <rect width="32" height="32" rx="8" fill="#c2410c" />
        <path
          d="M16 6c1 4 6 6.5 6 12a6 6 0 0 1-12 0c0-3 1.6-4.6 3-6 .2 2 1.2 3.2 2.5 3.6C15 12 15 9 16 6z"
          fill="#fff7ed"
        />
      </svg>
      Keepwarm
    </span>
  );
}

export function Layout() {
  const me = useSession();
  const [open, setOpen] = useState(false);
  const client = useQueryClient();
  const navigate = useNavigate();

  async function signOut() {
    await api.post("/auth/logout");
    client.clear();
    navigate("/login", { replace: true });
  }

  const links = (
    <nav aria-label="Main" className="flex flex-col gap-0.5">
      {NAV.map((item) => (
        <NavLink
          key={item.to}
          to={item.to}
          end={item.end}
          onClick={() => setOpen(false)}
          className={({ isActive }) =>
            `rounded-lg px-3 py-2 text-sm font-medium ${isActive ? "bg-ember-100 text-ember-900" : "text-stone-700 hover:bg-stone-200/60"}`
          }
        >
          {item.label}
        </NavLink>
      ))}
    </nav>
  );

  const account = (
    <div className="flex items-center gap-2 border-t border-stone-200 pt-3">
      <Avatar name={me.user.name} />
      <div className="min-w-0 flex-1">
        <p className="truncate text-sm font-medium">{me.user.name}</p>
        <p className="truncate text-xs text-stone-500">{me.workspace.name}</p>
      </div>
      <button
        type="button"
        onClick={signOut}
        className="rounded-md px-2 py-1 text-xs text-stone-600 hover:bg-stone-200"
      >
        Sign out
      </button>
    </div>
  );

  return (
    <div className="min-h-screen lg:grid lg:grid-cols-[15rem_minmax(0,1fr)]">
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:absolute focus:top-2 focus:left-2 focus:z-50 focus:rounded focus:bg-white focus:px-3 focus:py-2"
      >
        Skip to content
      </a>
      <header className="sticky top-0 z-30 flex items-center justify-between border-b border-stone-200 bg-stone-50/95 px-4 py-3 backdrop-blur lg:hidden">
        <Logo />
        <button
          type="button"
          aria-expanded={open}
          aria-controls="mobile-nav"
          onClick={() => setOpen(!open)}
          className="rounded-lg px-3 py-1.5 text-sm font-medium ring-1 ring-stone-300"
        >
          {open ? "Close" : "Menu"}
        </button>
      </header>
      {open ? (
        <div id="mobile-nav" className="border-b border-stone-200 bg-stone-50 px-4 pb-4 lg:hidden">
          {links}
          <div className="mt-3">{account}</div>
        </div>
      ) : null}
      <aside className="sticky top-0 hidden h-screen flex-col justify-between border-r border-stone-200 bg-stone-100/60 p-4 lg:flex">
        <div className="flex flex-col gap-6">
          <Logo className="px-2 text-lg" />
          {links}
        </div>
        {account}
      </aside>
      <main id="main" className="min-w-0 px-4 py-6 sm:px-6 lg:px-8">
        <Outlet />
      </main>
    </div>
  );
}
