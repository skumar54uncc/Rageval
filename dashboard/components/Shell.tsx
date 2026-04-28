"use client";

import Link from "next/link";

import type { DatasetPreset } from "@/lib/types";

export function DatasetToggle({ active }: { active: DatasetPreset }) {
  return (
    <div
      className="inline-flex rounded-md border border-zinc-200 bg-white p-0.5 shadow-sm dark:border-zinc-800 dark:bg-zinc-900/80 dark:shadow-none"
      role="tablist"
      aria-label="Evaluation dataset"
    >
      <Link
        href="/"
        prefetch
        scroll={false}
        className={`rounded px-3 py-1.5 text-xs font-medium transition-colors focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-600 ${
          active === "handwritten"
            ? "bg-zinc-100 text-zinc-900 shadow-sm dark:bg-zinc-800 dark:text-zinc-100"
            : "text-zinc-600 hover:bg-zinc-50 hover:text-zinc-900 dark:text-zinc-500 dark:hover:bg-zinc-800/70 dark:hover:text-zinc-200"
        }`}
        aria-current={active === "handwritten" ? "page" : undefined}
      >
        Hand-written
      </Link>
      <Link
        href="/?dataset=autoq"
        prefetch
        scroll={false}
        className={`rounded px-3 py-1.5 text-xs font-medium transition-colors focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-600 ${
          active === "autoq"
            ? "bg-zinc-100 text-zinc-900 shadow-sm dark:bg-zinc-800 dark:text-zinc-100"
            : "text-zinc-600 hover:bg-zinc-50 hover:text-zinc-900 dark:text-zinc-500 dark:hover:bg-zinc-800/70 dark:hover:text-zinc-200"
        }`}
        aria-current={active === "autoq" ? "page" : undefined}
      >
        AutoQ
      </Link>
    </div>
  );
}
