import { loadDashboardSnapshot } from "@/lib/loadSnapshot";
import type { DatasetPreset } from "@/lib/types";
import { Dashboard } from "@/components/Dashboard";

/** Required so `dataset` query actually changes Ragas payloads (not statically frozen at build). */
export const dynamic = "force-dynamic";

export type SearchParamsInput =
  | Record<string, string | string[] | undefined>
  | Promise<Record<string, string | string[] | undefined>>
  | undefined;

async function unwrapSearchParams(
  searchParams?: SearchParamsInput,
): Promise<Record<string, string | string[] | undefined>> {
  if (searchParams == null) return {};
  return await Promise.resolve(
    searchParams as Promise<Record<string, string | string[] | undefined>>,
  );
}

function resolvePreset(
  sp: Record<string, string | string[] | undefined>,
): DatasetPreset {
  const raw = sp.dataset;
  const v = Array.isArray(raw) ? raw[0] : raw;
  return v === "autoq" ? "autoq" : "handwritten";
}

export default async function Page(props: {
  searchParams?: SearchParamsInput;
}) {
  const sp = await unwrapSearchParams(props.searchParams);
  const preset = resolvePreset(sp);
  try {
    const snapshot = await loadDashboardSnapshot(preset);
    return <Dashboard snapshot={snapshot} />;
  } catch (e) {
    const msg = e instanceof Error ? e.message : "Unknown error";
    return (
      <main className="mx-auto min-h-screen max-w-lg px-6 py-24">
        <p className="text-[11px] font-medium uppercase tracking-wide text-zinc-500 dark:text-zinc-600">
          Error
        </p>
        <h1 className="mt-2 text-lg font-semibold text-zinc-900 dark:text-zinc-100">
          Evaluation data unavailable
        </h1>
        <p className="mt-3 text-sm leading-relaxed text-zinc-600 dark:text-zinc-500">{msg}</p>
        <p className="mt-8 text-[11px] leading-relaxed text-zinc-500 dark:text-zinc-600">
          Resolve from repo root:{" "}
          <kbd className="rounded border border-zinc-200 bg-zinc-50 px-1.5 py-0.5 font-mono text-zinc-600 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-400">
            cd dashboard
          </kbd>{" "}
          →{" "}
          <kbd className="rounded border border-zinc-200 bg-zinc-50 px-1.5 py-0.5 font-mono text-zinc-600 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-400">
            npm install
          </kbd>{" "}
          →{" "}
          <kbd className="rounded border border-zinc-200 bg-zinc-50 px-1.5 py-0.5 font-mono text-zinc-600 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-400">
            npm run sync-data
          </kbd>{" "}
          →{" "}
          <kbd className="rounded border border-zinc-200 bg-zinc-50 px-1.5 py-0.5 font-mono text-zinc-600 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-400">
            npm run dev
          </kbd>
        </p>
      </main>
    );
  }
}
