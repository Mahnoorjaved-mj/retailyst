const STEPS = ["Choose file", "Match columns", "Processing", "Report"];

/** Shows the four upload steps and which one the user is on (1 to 4). */
export function StepIndicator({ current }: { current: number }) {
  return (
    <ol aria-label="Upload steps" className="mb-6 grid gap-2 sm:grid-cols-4">
      {STEPS.map((label, index) => {
        const number = index + 1;
        const done = number < current;
        const active = number === current;
        return (
          <li
            key={label}
            aria-current={active ? "step" : undefined}
            className={`flex items-center gap-2 rounded-md border px-3 py-2 text-sm ${
              active
                ? "border-brand-500 bg-brand-50 font-medium text-brand-700"
                : done
                  ? "border-slate-200 bg-white text-slate-700"
                  : "border-slate-200 bg-white text-slate-400"
            }`}
          >
            <span
              aria-hidden
              className={`flex h-6 w-6 shrink-0 items-center justify-center rounded-full text-xs font-semibold ${
                active || done ? "bg-brand-600 text-white" : "bg-slate-200 text-slate-500"
              }`}
            >
              {done ? "✓" : number}
            </span>
            <span>
              <span className="sr-only">Step {number}: </span>
              {label}
              {done && <span className="sr-only"> (done)</span>}
            </span>
          </li>
        );
      })}
    </ol>
  );
}
