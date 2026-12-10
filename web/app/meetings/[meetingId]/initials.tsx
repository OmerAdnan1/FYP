const AVATAR_TONES = [
  "bg-indigo-100 text-indigo-800",
  "bg-emerald-100 text-emerald-800",
  "bg-amber-100 text-amber-800",
  "bg-sky-100 text-sky-800",
  "bg-rose-100 text-rose-800",
  "bg-violet-100 text-violet-800",
];

export /** A round badge with a person's initials; the same name always gets the same colour. */
function Initials({ name }: { name: string }) {
  const initials = name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((word) => word[0].toUpperCase())
    .join("");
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
      {initials || "?"}
    </span>
  );
}
