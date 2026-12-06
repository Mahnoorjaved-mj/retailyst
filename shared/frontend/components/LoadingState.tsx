import { Spinner } from "./Spinner";

export function LoadingState({ label = "Loading..." }: { label?: string }) {
  return (
    <div className="flex items-center justify-center gap-3 py-10 text-sm text-slate-500">
      <span className="text-brand-600">
        <Spinner size="md" label={label} />
      </span>
      {label}
    </div>
  );
}
