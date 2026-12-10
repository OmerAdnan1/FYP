/* The Brief step's checks (mockup p3). Run in the browser before Continue. */

export const MAX_RFP_BYTES = 50 * 1024 * 1024;
const MAX_NEED_LENGTH = 2000;
const RFP_EXTENSIONS = [".pdf", ".docx"];

/** Only the name and size: the browser never reads the file's text (rule 6). */
export type RfpFile = { name: string; size: number };

export type Brief = {
  need: string;
  counterpart: string;
  /** A datetime-local value, e.g. "2027-01-15T12:00", or "" for none. */
  deadline: string;
  projectName: string;
  file: RfpFile | null;
};

export type BriefErrors = Partial<Record<keyof Brief, string>>;

/** The problems with a brief, by field. Empty when it can go on. */
export function validateBrief(brief: Brief): BriefErrors {
  const errors: BriefErrors = {};
  if (!brief.need.trim()) {
    errors.need = "Say what you need.";
  } else if (brief.need.length > MAX_NEED_LENGTH) {
    errors.need = "Keep it under 2,000 characters.";
  }
  if (!brief.counterpart.trim()) {
    errors.counterpart = "Name who the document is for.";
  }
  if (!brief.projectName.trim()) {
    errors.projectName = "Give the project a name.";
  }
  if (brief.deadline && Number.isNaN(Date.parse(brief.deadline))) {
    errors.deadline = "Enter a date and time.";
  }
  const fileProblem = brief.file && checkRfpFile(brief.file);
  if (fileProblem) {
    errors.file = fileProblem;
  }
  return errors;
}

/** Why an RFP file can't be used, or null when it can: PDF or Word, up to 50 MB. */
export function checkRfpFile(file: RfpFile): string | null {
  const name = file.name.toLowerCase();
  if (!RFP_EXTENSIONS.some((extension) => name.endsWith(extension))) {
    return "Upload a PDF or Word file.";
  }
  if (file.size === 0) {
    return "The file is empty.";
  }
  if (file.size > MAX_RFP_BYTES) {
    return "The file is larger than 50 MB.";
  }
  return null;
}

/** The name filled in for the person until they type their own. */
export function suggestProjectName(counterpart: string): string {
  const name = counterpart.trim();
  return name ? `Tender response for ${name}` : "";
}
