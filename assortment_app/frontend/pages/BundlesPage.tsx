import { Card, EmptyState, LoadingState } from "@shared/index";

import { useBundles } from "../api";
import { AnalysisGate, QueryProblem } from "../components/AnalysisStates";
import { useBranch, useFeatureGuard } from "../context";
import { liftText, productNames } from "../format";

function BundleList({ branch }: { branch: string }) {
  const bundles = useBundles(branch);
  const forbidden = useFeatureGuard("bundles", bundles.error);

  if (bundles.isPending) return <LoadingState label="Loading bundle ideas..." />;
  if (bundles.isError) {
    return (
      <QueryProblem
        error={bundles.error}
        forbidden={forbidden}
        branch={branch}
        onRetry={() => void bundles.refetch()}
      />
    );
  }
  if (bundles.data.length === 0) {
    return (
      <EmptyState
        title="No bundle ideas yet"
        message="Bundles show when 2 or 3 products are often bought together."
      />
    );
  }
  return (
    <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
      {bundles.data.map((bundle) => (
        <Card key={bundle.id} title={productNames(bundle.products)}>
          <ul className="space-y-1 text-sm text-slate-700">
            <li>Bought together in {bundle.bills_count.toLocaleString()} bills</li>
            <li>{liftText(bundle.lift)}</li>
          </ul>
          <p className="mt-3 text-sm text-slate-600">{bundle.text}</p>
        </Card>
      ))}
    </div>
  );
}

export default function BundlesPage() {
  const branch = useBranch();
  return (
    <AnalysisGate branch={branch}>
      <p className="text-sm text-slate-600">
        Products that sell well together. Offer them as a bundle or a combo deal.
      </p>
      <BundleList branch={branch} />
    </AnalysisGate>
  );
}
