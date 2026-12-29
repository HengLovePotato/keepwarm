import { useEffect, useId, useState } from "react";

import { useCompanies, useContacts } from "../api/hooks";
import type { Ref } from "../api/types";
import { inputClass } from "./ui";

function useDebounced<T>(value: T, ms = 200): T {
  const [debounced, setDebounced] = useState(value);
  useEffect(() => {
    const timer = setTimeout(() => setDebounced(value), ms);
    return () => clearTimeout(timer);
  }, [value, ms]);
  return debounced;
}

/** A small accessible combobox: type to search, pick with mouse or arrow keys + Enter. */
function Picker({
  id,
  value,
  onChange,
  options,
  search,
  setSearch,
  placeholder,
  describedBy,
}: {
  id: string;
  value: Ref | null;
  onChange: (value: Ref | null) => void;
  options: Ref[];
  search: string;
  setSearch: (text: string) => void;
  placeholder: string;
  describedBy?: string;
}) {
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(0);
  const listId = useId();
  if (value) {
    return (
      <div className={`${inputClass} flex items-center justify-between`}>
        <span className="truncate">{value.name}</span>
        <button
          type="button"
          className="ml-2 text-xs text-stone-500 hover:text-red-700"
          onClick={() => onChange(null)}
          aria-label={`Clear ${value.name}`}
        >
          Clear
        </button>
      </div>
    );
  }
  return (
    <div className="relative">
      <input
        id={id}
        role="combobox"
        aria-expanded={open}
        aria-controls={listId}
        aria-autocomplete="list"
        aria-describedby={describedBy}
        className={inputClass}
        placeholder={placeholder}
        value={search}
        onChange={(event) => {
          setSearch(event.target.value);
          setOpen(true);
          setActive(0);
        }}
        onFocus={() => setOpen(true)}
        onBlur={() => setTimeout(() => setOpen(false), 150)}
        onKeyDown={(event) => {
          if (event.key === "ArrowDown") {
            event.preventDefault();
            setActive((i) => Math.min(i + 1, options.length - 1));
          } else if (event.key === "ArrowUp") {
            event.preventDefault();
            setActive((i) => Math.max(i - 1, 0));
          } else if (event.key === "Enter" && open && options[active]) {
            event.preventDefault();
            onChange(options[active]);
            setOpen(false);
          }
        }}
      />
      {open && options.length > 0 ? (
        <ul
          id={listId}
          role="listbox"
          className="absolute z-20 mt-1 max-h-56 w-full overflow-y-auto rounded-lg bg-white py-1 shadow-lg ring-1 ring-stone-200"
        >
          {options.map((option, index) => (
            <li
              key={option.id}
              role="option"
              aria-selected={index === active}
              className={`cursor-pointer px-3 py-1.5 text-sm ${index === active ? "bg-ember-50 text-ember-900" : ""}`}
              onMouseDown={(event) => {
                event.preventDefault();
                onChange(option);
                setOpen(false);
              }}
            >
              {option.name}
            </li>
          ))}
        </ul>
      ) : null}
    </div>
  );
}

export function ContactPicker(props: {
  id: string;
  value: Ref | null;
  onChange: (value: Ref | null) => void;
  describedBy?: string;
}) {
  const [search, setSearch] = useState("");
  const q = useDebounced(search);
  const contacts = useContacts({ q, limit: 8 });
  const options = (contacts.data?.items ?? []).map((c) => ({
    id: c.id,
    name: c.company ? `${c.full_name} · ${c.company.name}` : c.full_name,
  }));
  return (
    <Picker
      {...props}
      options={options}
      search={search}
      setSearch={setSearch}
      placeholder="Search contacts"
    />
  );
}

export function CompanyPicker(props: {
  id: string;
  value: Ref | null;
  onChange: (value: Ref | null) => void;
  describedBy?: string;
}) {
  const [search, setSearch] = useState("");
  const q = useDebounced(search);
  const companies = useCompanies(q, 8);
  const options = (companies.data?.items ?? []).map((c) => ({ id: c.id, name: c.name }));
  return (
    <Picker
      {...props}
      options={options}
      search={search}
      setSearch={setSearch}
      placeholder="Search companies"
    />
  );
}
