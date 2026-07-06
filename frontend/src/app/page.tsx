import { ApiPlayground } from "@/components/api-playground";

export default function Home() {
  return (
    <main className="min-h-screen overflow-hidden bg-[radial-gradient(circle_at_top,_rgba(244,174,94,0.18),_transparent_32%),radial-gradient(circle_at_85%_15%,_rgba(18,123,98,0.18),_transparent_22%),linear-gradient(180deg,_#f7f3ec_0%,_#f1eee8_48%,_#e7ece7_100%)] text-stone-900">
      <div className="mx-auto flex min-h-screen w-full max-w-7xl flex-col px-6 py-8 lg:px-10">
        <header className="flex items-center justify-between rounded-full border border-stone-200/80 bg-white/70 px-5 py-3 shadow-[0_8px_30px_rgba(16,24,40,0.06)] backdrop-blur">
          <div>
            <p className="text-xs font-semibold uppercase tracking-[0.28em] text-emerald-700">
              Civic Memory
            </p>
            <p className="text-sm text-stone-600">Local-first memory extraction MVP</p>
          </div>
          <div className="hidden rounded-full bg-stone-900 px-4 py-2 text-xs font-semibold text-white md:block">
            Next.js + FastAPI + PostgreSQL
          </div>
        </header>

        <section className="grid flex-1 gap-8 py-8 lg:grid-cols-[1.15fr_0.85fr] lg:items-stretch lg:py-12">
          <div className="relative overflow-hidden rounded-[2rem] border border-white/70 bg-stone-950 px-7 py-8 text-white shadow-[0_24px_90px_rgba(0,0,0,0.18)] sm:px-10 sm:py-10">
            <div className="absolute inset-0 bg-[linear-gradient(135deg,rgba(244,174,94,0.18),transparent_40%),linear-gradient(315deg,rgba(56,189,140,0.16),transparent_36%)]" />
            <div className="relative z-10 max-w-2xl space-y-6">
              <span className="inline-flex rounded-full border border-white/15 bg-white/10 px-3 py-1 text-xs font-medium uppercase tracking-[0.2em] text-emerald-200">
                Step 1 local workflow
              </span>
              <div className="space-y-4">
                <h1 className="max-w-xl text-4xl font-semibold tracking-tight sm:text-5xl lg:text-6xl">
                  Turn community records into searchable civic memory.
                </h1>
                <p className="max-w-2xl text-base leading-7 text-stone-300 sm:text-lg">
                  Upload a record, extract text locally, store it in PostgreSQL, and route questions through a
                  single API surface that can later swap in Vertex AI and Cloud Storage.
                </p>
              </div>

              <div className="grid gap-3 sm:grid-cols-3">
                <FeatureCard title="Upload" body="Multipart PDF intake to local storage." />
                <FeatureCard title="Process" body="OCR and knowledge extraction pipeline." />
                <FeatureCard title="Query" body="Evidence-backed answers with source snippets." />
              </div>
            </div>
          </div>

          <aside className="flex flex-col gap-4 rounded-[2rem] border border-stone-200/80 bg-white/80 p-5 shadow-[0_24px_90px_rgba(16,24,40,0.08)] backdrop-blur sm:p-6">
            <div className="rounded-[1.4rem] border border-stone-200 bg-stone-50 p-4">
              <p className="text-xs font-semibold uppercase tracking-[0.22em] text-stone-500">Backend status</p>
              <p className="mt-2 text-2xl font-semibold text-stone-900">Ready for local iteration</p>
              <p className="mt-1 text-sm leading-6 text-stone-600">
                FastAPI exposes upload, process, and query endpoints. Docker Compose ties in PostgreSQL for the
                first pass.
              </p>
            </div>

            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-1">
              <StatCard label="Frontend" value="Next.js app router" />
              <StatCard label="Backend" value="FastAPI + SQLAlchemy" />
              <StatCard label="Storage" value="Local now, GCS next" />
              <StatCard label="AI" value="Evidence-first retrieval pipeline" />
            </div>
          </aside>
        </section>

        <section className="pb-10">
          <ApiPlayground />
        </section>
      </div>
    </main>
  );
}

function FeatureCard({ title, body }: { title: string; body: string }) {
  return (
    <div className="rounded-2xl border border-white/10 bg-white/8 p-4 backdrop-blur-sm">
      <p className="text-sm font-semibold text-white">{title}</p>
      <p className="mt-2 text-sm leading-6 text-stone-300">{body}</p>
    </div>
  );
}

function StatCard({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-2xl border border-stone-200 bg-white px-4 py-4 shadow-sm">
      <p className="text-xs font-semibold uppercase tracking-[0.2em] text-stone-500">{label}</p>
      <p className="mt-2 text-sm font-medium text-stone-900">{value}</p>
    </div>
  );
}
