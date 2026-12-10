import { Badge } from "@/components/ui/badge";

/** The notices above the requirements (mockup p5). */
export function RequirementNotices({
  unclearToCheck,
  notDrafted,
  ignoredLines,
}: {
  unclearToCheck: number;
  notDrafted: number;
  /** RFP lines that read like instructions to Quorum and were ignored (rule 6). */
  ignoredLines: number;
}) {
  return (
    <p className="flex flex-wrap gap-2" data-testid="requirement-notices">
      {unclearToCheck > 0 && (
        <Badge tone="warning">{unclearToCheck} unclear: please check</Badge>
      )}
      {notDrafted > 0 && <Badge>{notDrafted} not drafted</Badge>}
      {ignoredLines === 1 && (
        <Badge>
          1 line in the RFP looked like an instruction and was ignored
        </Badge>
      )}
      {ignoredLines > 1 && (
        <Badge>
          {ignoredLines} lines in the RFP looked like instructions and were
          ignored
        </Badge>
      )}
    </p>
  );
}
