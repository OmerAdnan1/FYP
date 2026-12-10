import type { MeetingDetail } from "@/lib/api";

/** Fireflies' own summary: shown for reference, never outcomes or evidence (module plan). */
export function FirefliesNotes({ meeting }: { meeting: MeetingDetail }) {
  return (
    <section
      aria-labelledby="notes-heading"
      className="rounded-xl border border-dashed border-slate-300 bg-slate-50 p-5"
    >
      <h2 id="notes-heading" className="text-base font-semibold text-slate-900">
        Fireflies notes (reference only)
      </h2>
      <p className="mt-0.5 text-xs text-slate-500">
        Written by Fireflies. Not checked by Quorum, and never used as outcomes
        or evidence.
      </p>
      {meeting.reference_overview && (
        <p className="mt-3 text-sm leading-6 text-slate-700">
          {meeting.reference_overview}
        </p>
      )}
      {meeting.reference_action_items.length > 0 && (
        <ul className="mt-3 list-disc space-y-1 pl-5 text-sm text-slate-700">
          {meeting.reference_action_items.map((item, index) => (
            <li key={index}>{item}</li>
          ))}
        </ul>
      )}
    </section>
  );
}
