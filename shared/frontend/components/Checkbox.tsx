import { useId, type InputHTMLAttributes } from "react";

interface CheckboxProps extends Omit<InputHTMLAttributes<HTMLInputElement>, "type"> {
  label: string;
  description?: string;
}

export function Checkbox({ label, description, id, className = "", ...rest }: CheckboxProps) {
  const autoId = useId();
  const inputId = id ?? autoId;
  const helpId = `${inputId}-help`;
  return (
    <div className={`flex items-start gap-2 ${className}`}>
      <input
        id={inputId}
        type="checkbox"
        aria-describedby={description ? helpId : undefined}
        className="mt-0.5 h-4 w-4 rounded border-slate-300 accent-brand-600 disabled:cursor-not-allowed"
        {...rest}
      />
      <div>
        <label htmlFor={inputId} className="text-sm font-medium text-slate-800">
          {label}
        </label>
        {description && (
          <p id={helpId} className="text-xs text-slate-500">
            {description}
          </p>
        )}
      </div>
    </div>
  );
}
