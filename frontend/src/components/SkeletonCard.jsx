export function SkeletonCard() {
  return (
    <div
      aria-hidden="true"
      className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm"
    >
      <div className="aspect-[4/3] bg-slate-200 motion-safe:animate-pulse motion-reduce:animate-none" />
      <div className="space-y-3 p-4">
        <div className="h-5 w-24 rounded-full bg-slate-200 motion-safe:animate-pulse motion-reduce:animate-none" />
        <div className="h-5 w-3/4 rounded bg-slate-200 motion-safe:animate-pulse motion-reduce:animate-none" />
        <div className="h-4 w-full rounded bg-slate-200 motion-safe:animate-pulse motion-reduce:animate-none" />
        <div className="h-4 w-5/6 rounded bg-slate-200 motion-safe:animate-pulse motion-reduce:animate-none" />
        <div className="h-6 w-1/3 rounded bg-slate-200 motion-safe:animate-pulse motion-reduce:animate-none" />
      </div>
    </div>
  )
}
