import { useState } from "react";

import { Alert, Badge, Button, Card, Modal } from "@shared/index";

import { useDecideMatch } from "../../api/data";
import type { MatchProduct, ProductMatch } from "../../types";

function ProductBox({ letter, product }: { letter: "A" | "B"; product: MatchProduct }) {
  return (
    <div className="min-w-0 flex-1 rounded-md border border-slate-200 bg-slate-50 p-3">
      <p className="text-xs font-semibold text-slate-500">Product {letter}</p>
      <p className="font-medium break-words text-slate-900">{product.name ?? "(no name)"}</p>
      <dl className="mt-1 grid grid-cols-[auto_1fr] gap-x-2 text-sm text-slate-600">
        <dt>SKU</dt>
        <dd className="font-mono break-all">{product.sku ?? "-"}</dd>
        <dt>Category</dt>
        <dd>{product.category ?? "-"}</dd>
      </dl>
    </div>
  );
}

function productName(product: MatchProduct): string {
  return product.name ?? product.sku ?? "this product";
}

interface MatchCardProps {
  match: ProductMatch;
  /** Show the merge and reject buttons. */
  canDecide: boolean;
}

export function MatchCard({ match, canDecide }: MatchCardProps) {
  const decide = useDecideMatch();
  const [keep, setKeep] = useState<"a" | "b" | null>(null);
  const kept = keep === "a" ? match.product_a : match.product_b;
  const merged = keep === "a" ? match.product_b : match.product_a;
  const score = Math.round(match.score);

  function close() {
    decide.reset();
    setKeep(null);
  }

  return (
    <Card>
      <div className="mb-3 flex items-center justify-between gap-2">
        <Badge tone={score >= 95 ? "green" : score >= 85 ? "blue" : "amber"}>{score}% alike</Badge>
      </div>
      <div className="flex flex-col gap-3 md:flex-row">
        <ProductBox letter="A" product={match.product_a} />
        <ProductBox letter="B" product={match.product_b} />
      </div>
      {decide.isError && keep === null && (
        <div className="mt-3">
          <Alert tone="error">{decide.error.message}</Alert>
        </div>
      )}
      {canDecide && (
        <div className="mt-4 flex flex-wrap gap-2">
          <Button variant="secondary" onClick={() => setKeep("a")}>
            Keep A, merge B into it
          </Button>
          <Button variant="secondary" onClick={() => setKeep("b")}>
            Keep B, merge A into it
          </Button>
          <Button
            variant="ghost"
            loading={decide.isPending && keep === null}
            onClick={() => decide.mutate({ id: match.id, decision: "reject" })}
          >
            Not the same
          </Button>
        </div>
      )}

      <Modal
        open={keep !== null}
        onClose={close}
        title="Merge these products?"
        footer={
          <>
            <Button variant="secondary" onClick={close}>
              Cancel
            </Button>
            <Button
              loading={decide.isPending}
              onClick={() =>
                keep && decide.mutate({ id: match.id, decision: keep }, { onSuccess: close })
              }
            >
              Merge
            </Button>
          </>
        }
      >
        <div className="space-y-3 text-sm text-slate-700">
          {decide.isError && <Alert tone="error">{decide.error.message}</Alert>}
          <p>
            We keep <span className="font-medium">{productName(kept)}</span> and merge{" "}
            <span className="font-medium">{productName(merged)}</span> into it.
          </p>
          <p>All sales and stock of the merged product move to the kept product.</p>
        </div>
      </Modal>
    </Card>
  );
}
