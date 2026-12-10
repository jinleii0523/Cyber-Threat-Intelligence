const STYLES: Record<string, string> = {
  critical: "border-red-500/40 bg-red-500/15 text-red-300",
  high: "border-orange-500/40 bg-orange-500/15 text-orange-300",
  medium: "border-amber-500/40 bg-amber-500/15 text-amber-300",
  low: "border-emerald-500/40 bg-emerald-500/15 text-emerald-300",
  open: "border-sky-500/40 bg-sky-500/15 text-sky-300",
  acknowledged: "border-violet-500/40 bg-violet-500/15 text-violet-300",
  resolved: "border-emerald-500/40 bg-emerald-500/15 text-emerald-300",
  investigating: "border-amber-500/40 bg-amber-500/15 text-amber-300",
  contained: "border-violet-500/40 bg-violet-500/15 text-violet-300",
  closed: "border-slate-500/40 bg-slate-500/15 text-slate-300",
};

export function SeverityBadge({ value }: { value: string }) {
  const style = STYLES[value.toLowerCase()] ?? "border-slate-500/40 bg-slate-500/15 text-slate-300";
  return (
    <span
      className={`inline-flex items-center rounded-full border px-2 py-0.5 text-xs font-medium ${style}`}
    >
      {value}
    </span>
  );
}
