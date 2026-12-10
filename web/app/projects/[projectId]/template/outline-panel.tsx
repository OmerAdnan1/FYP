import { Card } from "@/components/ui/card";
import type { DocumentTypeOption } from "@/lib/projects/templates";

/** "Sections in a tender response" (mockup p4): the outline the draft will follow. */
export function OutlinePanel({ option }: { option: DocumentTypeOption }) {
  const fromRfp = option.sections.findIndex((s) => s.fromRequirements);
  return (
    <Card className="self-start p-5" aria-labelledby="outline-title">
      <h2 id="outline-title" className="font-semibold">
        Sections in a {option.label.toLowerCase()}
      </h2>
      <p className="mt-1 text-sm text-gray-600">
        From the {option.outlineName} outline.
        {fromRfp >= 0 &&
          ` Section ${fromRfp + 1} is filled from the RFP in the next step.`}
      </p>
      <ol className="mt-3 divide-y divide-gray-100 border-t border-gray-100">
        {option.sections.map((section, index) => (
          <li
            key={section.title}
            className={`flex gap-3 px-2 py-2.5 text-sm ${section.fromRequirements ? "rounded-md bg-brand-50" : ""}`}
          >
            <span className="w-4 text-gray-500">{index + 1}</span>
            <span>
              <span className={section.fromRequirements ? "font-semibold" : ""}>
                {section.title}
              </span>
              {section.note && (
                <span className="block text-xs text-gray-600">
                  {section.note}
                </span>
              )}
            </span>
          </li>
        ))}
      </ol>
    </Card>
  );
}
