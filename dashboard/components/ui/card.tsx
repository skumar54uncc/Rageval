import type { ReactNode } from "react";

type CardProps = {
  title: string;
  description?: ReactNode;
  action?: ReactNode;
  children: ReactNode;
  className?: string;
  bleed?: boolean;
};

export function Card({
  title,
  description,
  action,
  children,
  className = "",
  bleed = false,
}: CardProps) {
  return (
    <section
      className={`overflow-hidden rounded-lg border border-zinc-200 bg-white shadow-sm ring-1 ring-black/[0.03] dark:border-zinc-800 dark:bg-zinc-950 dark:ring-white/[0.04] ${className}`}
    >
      <header className="flex flex-col gap-1 border-b border-zinc-200 px-5 py-4 dark:border-zinc-800 sm:flex-row sm:items-start sm:justify-between">
        <div>
          <h2 className="text-sm font-semibold tracking-tight text-zinc-900 dark:text-zinc-100">
            {title}
          </h2>
          {description ? (
            <div className="mt-0.5 max-w-xl text-xs leading-relaxed text-zinc-600 dark:text-zinc-500">
              {description}
            </div>
          ) : null}
        </div>
        {action ? <div className="flex shrink-0 gap-2">{action}</div> : null}
      </header>
      <div className={bleed ? "" : "p-5"}>{children}</div>
    </section>
  );
}
