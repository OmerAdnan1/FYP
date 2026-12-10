/**
 * Shown on any screen that uses demo fixtures (plan #42), so nobody mistakes it for
 * a working feature. `children` says what is demo on this screen.
 */
export function DemoNotice({ children }: { children: React.ReactNode }) {
  return (
    <p
      role="note"
      data-testid="demo-notice"
      className="flex items-start gap-2 rounded-lg border border-dashed border-amber-400 bg-amber-50 px-3 py-2 text-sm text-amber-900"
    >
      <span className="rounded-full bg-amber-200 px-2 py-0.5 text-xs font-semibold whitespace-nowrap">
        Demo data
      </span>
      <span>{children}</span>
    </p>
  );
}
