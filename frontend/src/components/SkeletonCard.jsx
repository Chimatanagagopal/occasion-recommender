export function SkeletonCard() {
  return (
    <div
      aria-hidden="true"
      className="overflow-hidden rounded-2xl border border-slate-200/80 bg-white shadow-card"
    >
      <div className="aspect-[4/5] bg-violet-100 motion-safe:animate-pulse motion-reduce:animate-none" />
      <div className="space-y-3 p-4 sm:p-5">
        <div className="h-3 w-20 rounded bg-slate-200 motion-safe:animate-pulse motion-reduce:animate-none" />
        <div className="h-5 w-4/5 rounded bg-slate-200 motion-safe:animate-pulse motion-reduce:animate-none" />
        <div className="h-5 w-2/3 rounded bg-slate-200 motion-safe:animate-pulse motion-reduce:animate-none" />
        <div className="h-5 w-24 rounded-full bg-violet-100 motion-safe:animate-pulse motion-reduce:animate-none" />
        <div className="h-4 w-full rounded bg-slate-100 motion-safe:animate-pulse motion-reduce:animate-none" />
        <div className="h-4 w-5/6 rounded bg-slate-100 motion-safe:animate-pulse motion-reduce:animate-none" />
        <div className="h-7 w-1/3 rounded bg-slate-200 motion-safe:animate-pulse motion-reduce:animate-none" />
        <div className="h-6 w-3/4 rounded-full bg-slate-100 motion-safe:animate-pulse motion-reduce:animate-none" />
      </div>
    </div>
  )
}
