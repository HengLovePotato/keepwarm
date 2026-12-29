import { useState } from "react";

import { ApiError, api } from "../api/client";
import { useAction, useTasks, useUsers } from "../api/hooks";
import type { Task } from "../api/types";
import { TaskRow } from "../components/tasks";
import {
  Button,
  Card,
  EmptyState,
  ErrorBanner,
  Field,
  inputClass,
  Loading,
  PageHeader,
  Tabs,
} from "../components/ui";
import { addDays } from "../lib/format";
import { useSession } from "../lib/session";

function NewTaskForm() {
  const { today, user } = useSession();
  const users = useUsers();
  const [title, setTitle] = useState("");
  const [due, setDue] = useState(addDays(today, 1));
  const [assignee, setAssignee] = useState(user.id);
  const create = useAction(() =>
    api.post("/tasks", { title, due_date: due, assignee_id: assignee }),
  );
  const errors = create.error instanceof ApiError ? create.error.fieldErrors : {};
  return (
    <form
      className="grid gap-3 sm:grid-cols-[1fr_10rem_10rem_auto] sm:items-end"
      onSubmit={async (event) => {
        event.preventDefault();
        await create.mutateAsync(undefined);
        setTitle("");
      }}
    >
      <Field label="New task" error={errors.title}>
        {(id) => (
          <input
            id={id}
            className={inputClass}
            placeholder="e.g. Update the 2027 price list"
            value={title}
            onChange={(event) => setTitle(event.target.value)}
          />
        )}
      </Field>
      <Field label="Due" error={errors.due_date}>
        {(id) => (
          <input
            id={id}
            type="date"
            min={today}
            className={inputClass}
            value={due}
            onChange={(event) => setDue(event.target.value)}
          />
        )}
      </Field>
      <Field label="For">
        {(id) => (
          <select
            id={id}
            className={inputClass}
            value={assignee}
            onChange={(event) => setAssignee(Number(event.target.value))}
          >
            {(users.data ?? [])
              .filter((u) => u.active)
              .map((u) => (
                <option key={u.id} value={u.id}>
                  {u.id === user.id ? "Me" : u.name}
                </option>
              ))}
          </select>
        )}
      </Field>
      <Button type="submit" busy={create.isPending} disabled={!title.trim()}>
        Add
      </Button>
      <div className="sm:col-span-4">
        <ErrorBanner error={create.error && !Object.keys(errors).length ? create.error : null} />
      </div>
    </form>
  );
}

function Group({ title, tasks, tone }: { title: string; tasks: Task[]; tone?: string }) {
  if (!tasks.length) return null;
  return (
    <div>
      <h2
        className={`mt-4 text-xs font-semibold tracking-wide uppercase ${tone ?? "text-stone-500"}`}
      >
        {title} ({tasks.length})
      </h2>
      <ul className="divide-y divide-stone-100">
        {tasks.map((task) => (
          <TaskRow key={task.id} task={task} />
        ))}
      </ul>
    </div>
  );
}

export function TasksPage() {
  const { today } = useSession();
  const [scope, setScope] = useState<"mine" | "all">("mine");
  const [status, setStatus] = useState<"open" | "done">("open");
  const tasks = useTasks({ scope, status });
  const list = tasks.data ?? [];
  return (
    <>
      <PageHeader title="Tasks" />
      <Card className="mb-5">
        <NewTaskForm />
      </Card>
      <div className="mb-2 flex flex-wrap gap-3">
        <Tabs
          label="Whose tasks"
          value={scope}
          onChange={setScope}
          options={[
            { value: "mine", label: "Mine" },
            { value: "all", label: "Everyone" },
          ]}
        />
        <Tabs
          label="Task status"
          value={status}
          onChange={setStatus}
          options={[
            { value: "open", label: "To do" },
            { value: "done", label: "Done" },
          ]}
        />
      </div>
      {tasks.isPending ? (
        <Loading />
      ) : tasks.error ? (
        <ErrorBanner error={tasks.error} />
      ) : list.length === 0 ? (
        <div className="mt-4">
          <EmptyState title={status === "open" ? "Nothing to do" : "Nothing finished yet"} />
        </div>
      ) : status === "open" ? (
        <Card>
          <Group
            title="Overdue"
            tone="text-red-700"
            tasks={list.filter((t) => t.due_date < today)}
          />
          <Group
            title="Today"
            tone="text-ember-800"
            tasks={list.filter((t) => t.due_date === today)}
          />
          <Group title="Upcoming" tasks={list.filter((t) => t.due_date > today)} />
        </Card>
      ) : (
        <Card>
          <ul className="divide-y divide-stone-100">
            {list.map((task) => (
              <TaskRow key={task.id} task={task} />
            ))}
          </ul>
        </Card>
      )}
    </>
  );
}
