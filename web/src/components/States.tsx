import { AlertCircle, Inbox, Loader2 } from "lucide-react";
import { ApiError } from "../api/client";
import { cn } from "../lib/cn";

/** Loading state. Every view has one; none renders a bare blank panel. */
export function Loading({ label = "Loading", className }: { label?: string; className?: string }) {
  return (
    <div
      role="status"
      aria-live="polite"
      className={cn("flex items-center gap-3 p-6 text-sm text-muted", className)}
    >
      <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
      {label}…
    </div>
  );
}

/** Empty state. Says what would fill it, not just that it is empty. */
export function Empty({ title, hint }: { title: string; hint?: string }) {
  return (
    <div className="flex flex-col items-center gap-2 rounded-lg border border-dashed border-border p-10 text-center">
      <Inbox className="h-6 w-6 text-muted" aria-hidden="true" />
      <p className="font-medium">{title}</p>
      {hint ? <p className="max-w-md text-sm text-muted">{hint}</p> : null}
    </div>
  );
}

/**
 * Error state.
 *
 * Shows the request id when the server supplied one, because "quote the
 * request id" is only usable advice if the id is on screen. A transient error
 * (429/503) is described as something to retry; anything else is described as
 * a failure, without inventing a cause.
 */
export function ErrorState({
  error,
  onRetry,
}: {
  error: unknown;
  onRetry?: () => void;
}) {
  const apiError = error instanceof ApiError ? error : null;
  const message =
    apiError?.message ??
    (error instanceof Error ? error.message : "Something went wrong.");

  return (
    <div
      role="alert"
      className="rounded-lg border border-danger/40 bg-danger/10 p-4 text-sm"
    >
      <div className="flex items-start gap-2">
        <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-danger" aria-hidden="true" />
        <div className="min-w-0 space-y-2">
          <p className="font-medium">
            {apiError?.isTransient
              ? "The service is busy or rate limited"
              : "Request failed"}
          </p>
          <p className="text-muted">{message}</p>

          {apiError?.details?.length ? (
            <ul className="list-disc space-y-0.5 pl-5 text-muted">
              {apiError.details.map((detail, index) => (
                <li key={index}>
                  {detail.field ? <code>{detail.field}</code> : null}{" "}
                  {detail.message}
                </li>
              ))}
            </ul>
          ) : null}

          {apiError?.retryAfterSeconds ? (
            <p className="text-muted">
              Retry after about {apiError.retryAfterSeconds} seconds.
            </p>
          ) : null}

          {apiError?.requestId ? (
            <p className="text-xs text-muted">
              Request id: <code className="font-mono">{apiError.requestId}</code>
            </p>
          ) : null}

          {onRetry ? (
            <button
              type="button"
              onClick={onRetry}
              className="rounded-md border border-border bg-surface px-3 py-1.5 font-medium hover:bg-surface-2"
            >
              Try again
            </button>
          ) : null}
        </div>
      </div>
    </div>
  );
}

/** A value the API did not supply. Never a zero, never a dash. */
export function NotAvailable({ hint }: { hint?: string }) {
  return (
    <span className="text-muted italic" title={hint ?? "The API did not return this value"}>
      not available
    </span>
  );
}
