import type { ButtonHTMLAttributes } from "react";

export type ButtonVariant = "primary" | "secondary" | "link";
export type ButtonSize = "md" | "sm";

const VARIANT_CLASSES: Record<ButtonVariant, string> = {
  primary:
    "bg-brand-700 text-white hover:bg-brand-800 disabled:bg-brand-300 font-semibold",
  secondary:
    "border border-gray-300 bg-white text-gray-900 hover:bg-gray-50 disabled:text-gray-400 font-semibold",
  link: "text-brand-700 underline underline-offset-2 hover:text-brand-900 font-semibold",
};

const SIZE_CLASSES: Record<ButtonSize, string> = {
  md: "px-4 py-2.5 text-sm",
  sm: "px-3 py-1.5 text-sm",
};

/**
 * Classes for a button. Exported so a Next.js <Link> can look like a button
 * ("Continue the draft") while staying a link for the keyboard and screen readers.
 */
export function buttonClassName(
  variant: ButtonVariant = "primary",
  size: ButtonSize = "md",
): string {
  const box = variant === "link" ? "" : `rounded-md ${SIZE_CLASSES[size]}`;
  return [
    "inline-flex items-center justify-center gap-2 transition-colors",
    "focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-500",
    "disabled:cursor-not-allowed",
    box,
    VARIANT_CLASSES[variant],
  ].join(" ");
}

type ButtonProps = ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: ButtonVariant;
  size?: ButtonSize;
};

export function Button({
  variant = "primary",
  size = "md",
  className = "",
  type = "button",
  ...props
}: ButtonProps) {
  return (
    <button
      type={type}
      className={`${buttonClassName(variant, size)} ${className}`}
      {...props}
    />
  );
}
