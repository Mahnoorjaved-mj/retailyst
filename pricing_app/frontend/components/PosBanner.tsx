import { Alert } from "@shared/index";

/** Shown wherever prices are suggested or exported. */
export function PosBanner() {
  return (
    <Alert tone="info">
      <strong>Retailyst never changes prices in your POS.</strong> You decide on each suggestion.
      Accepted prices are exported as a file that you load into your POS yourself.
    </Alert>
  );
}
