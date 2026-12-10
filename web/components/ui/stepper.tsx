import Link from "next/link";

import { stepStatuses, type StepStatus } from "./steps";

export type Step = {
  label: string;
  /** Where a finished step goes back to. Upcoming steps are never links. */
  href?: string;
};

/**
 * The guided-flow progress line: done steps get a tick, the current step is
 * outlined and named for screen readers with aria-current.
 */
export function Stepper({
  steps,
  currentIndex,
}: {
  steps: Step[];
  currentIndex: number;
}) {
  const statuses = stepStatuses(steps.length, currentIndex);
  return (
    <nav aria-label="Progress">
      <ol className="flex items-center">
        {steps.map((step, index) => (
          <li
            key={step.label}
            className={`flex items-center ${index < steps.length - 1 ? "flex-1" : ""}`}
          >
            <StepLabel
              step={step}
              number={index + 1}
              status={statuses[index]}
            />
            {index < steps.length - 1 && (
              <span
                aria-hidden="true"
                className={`mx-3 h-0.5 min-w-4 flex-1 ${statuses[index] === "done" ? "bg-brand-700" : "bg-gray-200"}`}
              />
            )}
          </li>
        ))}
      </ol>
    </nav>
  );
}

function StepLabel({
  step,
  number,
  status,
}: {
  step: Step;
  number: number;
  status: StepStatus;
}) {
  const content = (
    <>
      <StepCircle number={number} status={status} />
      <span
        className={`text-sm whitespace-nowrap ${status === "current" ? "font-semibold text-gray-900" : "text-gray-600"}`}
      >
        {step.label}
        {status === "done" && <span className="sr-only"> (done)</span>}
      </span>
    </>
  );
  const className = "flex items-center gap-2";
  if (status === "done" && step.href) {
    return (
      <Link
        href={step.href}
        className={`${className} rounded hover:underline focus-visible:outline-2 focus-visible:outline-brand-500`}
      >
        {content}
      </Link>
    );
  }
  return (
    <span
      className={className}
      aria-current={status === "current" ? "step" : undefined}
    >
      {content}
    </span>
  );
}

function StepCircle({
  number,
  status,
}: {
  number: number;
  status: StepStatus;
}) {
  if (status === "done") {
    return (
      <span
        aria-hidden="true"
        className="flex size-6 items-center justify-center rounded-full bg-brand-700 text-white"
      >
        <svg viewBox="0 0 16 16" className="size-3.5" fill="none">
          <path
            d="M3.5 8.5l3 3 6-7"
            stroke="currentColor"
            strokeWidth="2"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
        </svg>
      </span>
    );
  }
  return (
    <span
      aria-hidden="true"
      className={`flex size-6 items-center justify-center rounded-full border text-xs ${status === "current" ? "border-2 border-brand-700 font-semibold text-brand-700" : "border-gray-300 text-gray-500"}`}
    >
      {number}
    </span>
  );
}
