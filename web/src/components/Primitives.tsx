import type { ReactNode } from "react";
import { cn } from "../lib/cn";

export function Card({
  title,
  description,
  actions,
  children,
  className,
}: {
  title?: ReactNode;
  description?: ReactNode;
  actions?: ReactNode;
  children: ReactNode;
  className?: string;
}) {
  return (
    <section
      className={cn(
        "rounded-lg border border-border bg-surface shadow-sm",
        className,
      )}
    >
      {title || actions ? (
        <header className="flex flex-wrap items-start justify-between gap-3 border-b border-border px-4 py-3">
          <div className="min-w-0">
            {title ? <h2 className="font-semibold leading-tight">{title}</h2> : null}
            {description ? (
              <p className="mt-1 text-sm text-muted">{description}</p>
            ) : null}
          </div>
          {actions ? <div className="flex items-center gap-2">{actions}</div> : null}
        </header>
      ) : null}
      <div className="p-4">{children}</div>
    </section>
  );
}

type Tone = "neutral" | "accent" | "ok" | "warn" | "danger";

const TONES: Record<Tone, string> = {
  neutral: "border-border bg-surface-2 text-fg",
  accent: "border-accent/40 bg-accent/10 text-accent",
  ok: "border-ok/40 bg-ok/10 text-ok",
  warn: "border-warn/40 bg-warn/15 text-warn",
  danger: "border-danger/40 bg-danger/10 text-danger",
};

export function Badge({
  children,
  tone = "neutral",
  className,
  title,
}: {
  children: ReactNode;
  tone?: Tone;
  className?: string;
  title?: string;
}) {
  return (
    <span
      title={title}
      className={cn(
        "inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-xs font-medium",
        TONES[tone],
        className,
      )}
    >
      {children}
    </span>
  );
}

export function Stat({
  label,
  value,
  hint,
}: {
  label: string;
  value: ReactNode;
  hint?: string;
}) {
  // The hint lives INSIDE the <dd>, not beside it.
  //
  // A <dl> may contain only <dt>/<dd> pairs, optionally wrapped in a <div>,
  // and that <div> may contain nothing else. A sibling <p> made the markup
  // invalid and was reported by axe as `definition-list (serious)` on four
  // pages. A <dd> may contain flow content, so moving the hint inside it is
  // valid markup with the same rendering - and it is also better semantics:
  // the hint describes the value, so it belongs with the value.
  return (
    <div className="rounded-md border border-border bg-surface-2 px-3 py-2">
      <dt className="text-xs uppercase tracking-wide text-muted">{label}</dt>
      <dd className="mt-0.5 text-sm font-semibold tabular-nums">
        {value}
        {hint ? <p className="mt-0.5 text-xs font-normal text-muted">{hint}</p> : null}
      </dd>
    </div>
  );
}

export function Table({
  head,
  children,
  caption,
  className,
}: {
  head: ReactNode;
  children: ReactNode;
  caption?: string;
  className?: string;
}) {
  return (
    <div className="overflow-x-auto">
      <table className={cn("w-full border-collapse text-sm", className)}>
        {caption ? <caption className="sr-only">{caption}</caption> : null}
        <thead className="border-b border-border text-left text-xs uppercase tracking-wide text-muted">
          {head}
        </thead>
        <tbody>{children}</tbody>
      </table>
    </div>
  );
}

export function Th({
  children,
  numeric,
  className,
  scope = "col",
}: {
  children?: ReactNode;
  numeric?: boolean;
  className?: string;
  scope?: "col" | "row";
}) {
  return (
    <th
      scope={scope}
      className={cn("px-3 py-2 font-medium", numeric && "text-right", className)}
    >
      {children}
    </th>
  );
}

export function Td({
  children,
  numeric,
  className,
}: {
  children?: ReactNode;
  numeric?: boolean;
  className?: string;
}) {
  return (
    <td
      className={cn(
        "border-b border-border px-3 py-2 align-top",
        numeric && "text-right tabular-nums",
        className,
      )}
    >
      {children}
    </td>
  );
}

export function Button({
  children,
  variant = "primary",
  className,
  ...rest
}: React.ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: "primary" | "secondary" | "ghost";
}) {
  const variants = {
    primary:
      "bg-accent text-accent-fg hover:opacity-90 disabled:opacity-50",
    secondary:
      "border border-border bg-surface hover:bg-surface-2 disabled:opacity-50",
    ghost: "hover:bg-surface-2 disabled:opacity-50",
  } as const;
  return (
    <button
      {...rest}
      className={cn(
        "inline-flex items-center justify-center gap-2 rounded-md px-3 py-1.5 text-sm font-medium disabled:cursor-not-allowed",
        variants[variant],
        className,
      )}
    >
      {children}
    </button>
  );
}
