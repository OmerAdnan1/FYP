import type { HTMLAttributes } from "react";

/** A white panel with a light border, the main building block of every screen. */
export function Card({
  className = "",
  ...props
}: HTMLAttributes<HTMLElement>) {
  return (
    <section
      className={`rounded-xl border border-gray-200 bg-white ${className}`}
      {...props}
    />
  );
}
