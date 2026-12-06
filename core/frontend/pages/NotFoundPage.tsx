import { Link } from "react-router";

import { Card } from "@shared/index";

export default function NotFoundPage() {
  return (
    <Card title="Page not found">
      <p className="text-sm text-slate-600">
        This page does not exist.{" "}
        <Link to="/" className="font-medium text-brand-700 hover:underline">
          Go to the home page
        </Link>
      </p>
    </Card>
  );
}
