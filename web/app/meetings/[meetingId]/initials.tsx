import { initials } from "@/components/ui/initials";

const AVATAR_TONES = [
  "bg-brand-50 text-brand-800",
  "bg-amber-50 text-amber-800",
  "bg-sky-50 text-sky-800",
  "bg-rose-50 text-rose-800",
  "bg-violet-50 text-violet-800",
  "bg-green-50 text-green-800",
];

/** A round badge with a person's initials; the same name always gets the same colour. */
export function Initials({ name }: { name: string }) {
  let sum = 0;
  for (const character of name) {
    sum += character.charCodeAt(0);
  }
  const tone = AVATAR_TONES[sum % AVATAR_TONES.length];
  return (
    <span
      aria-hidden
      className={`flex size-8 shrink-0 items-center justify-center rounded-full text-xs font-semibold ${tone}`}
    >
      {initials(name)}
    </span>
  );
}
