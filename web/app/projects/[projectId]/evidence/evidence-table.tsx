"use client";

import { useState } from "react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { evidenceBadge } from "@/lib/projects/evidence";
import type { EvidenceRow, Requirement } from "@/lib/projects/types";

/** How many rows show before "Show all". */
const FIRST_ROWS = 7;

/**
 * Each requirement with the best passages in the company's own documents (mockup
 * p6). Rows that need a person come first.
 */
export function EvidenceTable({
  pairs,
}: {
  pairs: { requirement: Requirement; row: EvidenceRow }[];
}) {
  const [showAll, setShowAll] = useState(false);
  const ordered = [
    ...pairs.filter((p) => p.row.status !== "Supported"),
    ...pairs.filter((p) => p.row.status === "Supported"),
  ];
  const shown = showAll ? ordered : ordered.slice(0, FIRST_ROWS);

  return (
    <Card className="overflow-hidden">
      <table className="w-full text-left text-sm">
        <thead className="border-b border-gray-200 bg-gray-50 text-xs text-gray-600">
          <tr>
            <th scope="col" className="w-1/3 px-4 py-3 font-medium">
              Requirement
            </th>
            <th scope="col" className="px-4 py-3 font-medium">
              Best evidence
            </th>
            <th scope="col" className="w-32 px-4 py-3 font-medium">
              Status
            </th>
          </tr>
        </thead>
        <tbody className="divide-y divide-gray-100">
          {shown.map(({ requirement, row }) => (
            <EvidenceRowView
              key={requirement.id}
              requirement={requirement}
              row={row}
            />
          ))}
        </tbody>
      </table>
      {ordered.length > FIRST_ROWS && (
        <div className="border-t border-gray-100 px-4 py-3">
          <Button variant="link" onClick={() => setShowAll(!showAll)}>
            {showAll ? "Show fewer" : `Show all ${ordered.length} requirements`}
          </Button>
        </div>
      )}
    </Card>
  );
}

function EvidenceRowView({
  requirement,
  row,
}: {
  requirement: Requirement;
  row: EvidenceRow;
}) {
  const badge = evidenceBadge(row.status);
  const conflict = row.status === "Conflict";
  return (
    <tr data-testid="evidence-row" className={conflict ? "bg-red-50" : ""}>
      <td className="px-4 py-3 align-top">
        <p className="font-semibold text-gray-700">{requirement.clause}</p>
        <p>{requirement.text}</p>
      </td>
      <td className="space-y-2 px-4 py-3 align-top">
        {row.passages.map((passage, index) => (
          <figure key={index}>
            <blockquote
              className={`border-l-2 pl-3 text-gray-800 ${conflict ? "border-red-600" : "border-brand-300"}`}
            >
              {passage.quote}
            </blockquote>
            <figcaption className="mt-1 pl-3 text-xs font-semibold text-brand-700">
              {passage.source} · {passage.location}
            </figcaption>
          </figure>
        ))}
        {row.note && <p className="text-xs text-gray-600">{row.note}</p>}
      </td>
      <td className="px-4 py-3 align-top">
        <Badge tone={badge.tone}>{badge.label}</Badge>
      </td>
    </tr>
  );
}
