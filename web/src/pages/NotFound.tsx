import { Link } from "react-router";

import { EmptyState } from "../components/ui";

export function NotFoundPage() {
  return (
    <EmptyState title="That page doesn't exist">
      <Link to="/" className="text-ember-800 underline">
        Back to today
      </Link>
    </EmptyState>
  );
}
