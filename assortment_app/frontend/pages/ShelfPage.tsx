import { Badge, Card, EmptyState, LoadingState } from "@shared/index";

import { useShelfSuggestions } from "../api";
import { AnalysisGate, QueryProblem } from "../components/AnalysisStates";
import { useBranch, useFeatureGuard } from "../context";

function SuggestionList({ branch }: { branch: string }) {
  const shelf = useShelfSuggestions(branch);
  const forbidden = useFeatureGuard("shelf", shelf.error);

  if (shelf.isPending) return <LoadingState label="Loading shelf suggestions..." />;
  if (shelf.isError) {
    return (
      <QueryProblem
        error={shelf.error}
        forbidden={forbidden}
        branch={branch}
        onRetry={() => void shelf.refetch()}
      />
    );
  }
  if (shelf.data.length === 0) {
    return (
      <EmptyState
        title="No shelf suggestions yet"
        message="Suggestions show when products from different places are often bought together."
      />
    );
  }
  return (
    <Card>
      <ol className="divide-y divide-slate-100">
        {shelf.data.map((item) => (
          <li
            key={`${item.product.id}-${item.place_near.id}`}
            className="py-3 first:pt-0 last:pb-0"
          >
            <p className="text-sm font-medium text-slate-900">
              Place {item.product.name} near {item.place_near.name}
            </p>
            <p className="mt-0.5 text-sm text-slate-600">{item.text}</p>
            <div className="mt-2 flex flex-wrap items-center gap-2 text-xs text-slate-500">
              <Badge tone="blue">{item.product.category ?? "No category"}</Badge>
              <span aria-hidden>→</span>
              <Badge tone="gray">{item.place_near.category ?? "No category"}</Badge>
              <span>Bought together in {item.bills_count.toLocaleString()} bills</span>
            </div>
          </li>
        ))}
      </ol>
    </Card>
  );
}

export default function ShelfPage() {
  const branch = useBranch();
  return (
    <AnalysisGate branch={branch}>
      <p className="text-sm text-slate-600">
        Put these products close to each other so customers find both.
      </p>
      <SuggestionList branch={branch} />
    </AnalysisGate>
  );
}
