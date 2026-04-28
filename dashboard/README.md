# GraphRAG evaluation dashboard

Next.js dashboard for Ragas aggregates, win rates, KG audit snapshots, and Matplotlib exports from `eval_outputs/`.

## Why Next.js / not Streamlit

- **Deploys cleanly on Vercel** (SSR + static asset hosting). Streamlit is a long-lived Python web server — not native to Vercel’s serverless model.
- **Fast, professional UX** via React + Tailwind + Recharts.
- Offline CSV/JSON are **copied at build time** (`scripts/sync-eval-data.mjs`) so the dashboard works on every deploy without a live Neo4j connection.

## Local development

Prerequisites: repo includes generated `eval_outputs/` (git-tracked CSV/JSON/figures).

```bash
cd dashboard
npm install
npm run sync-data   # copies ../eval_outputs/* → public/data/eval
npm run dev
```

Open [http://localhost:3000](http://localhost:3000).

- **Hand-written / AutoQ** — use the header controls (or `/?dataset=autoq` for AutoQ). The homepage is **dynamic** so the server reloads the correct CSV bundle per query.
- **Light / dark** — sun/moon toggle in the header; preference is stored in `localStorage` (`graphrag-eval-dashboard-theme`).

## Deploy on Vercel

1. Push the repository to GitHub.
2. [Import the project](https://vercel.com/new) → select repo.
3. **Root Directory**: set to `dashboard`.
4. **Build**: default `npm run build` (runs `sync-data` first via `prebuild`).
5. **Output**: `.next/` (automatic for Next.js).
6. Deploy.

If `eval_outputs` is missing during build on Vercel, the dashboard page will render the “data not found” fallback — regenerate outputs locally (`python eval/run_week3_pipeline.py`, etc.), run `npm run sync-data`, commit **`dashboard/public/data/eval/**` if you prefer not to depend only on CI sync (optional).

Environment variables **are optional** — this dashboard only reads synced static files unless you extend it later for live telemetry.
