import { Link } from "react-router-dom";
import { Card } from "../components/ui";

export function NotYet({ title }: { title: string }) {
  return (
    <Card>
      <h1 className="display text-2xl font-semibold text-ink-900">{title}</h1>
      <p className="mt-2 max-w-lg text-sm text-ink-600">
        This screen is not built yet in this build. The API behind it is implemented and tested; only the interface is missing.
      </p>
      <p className="mt-3 text-xs text-ink-500">
        <Link className="font-semibold text-brand-700 hover:underline" to="/">Back to today</Link>
      </p>
    </Card>
  );
}
