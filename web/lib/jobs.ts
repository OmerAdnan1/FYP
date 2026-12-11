import type { components } from "./api-types";

export type Job = components["schemas"]["JobOut"];

type WaitOptions = {
  /** Called after every check, so the screen can say why it is still waiting. */
  onProgress?: (job: Job) => void;
  intervalMs?: number;
  timeoutMs?: number;
  sleep?: (ms: number) => Promise<void>;
};

const wait = (ms: number) =>
  new Promise<void>((resolve) => setTimeout(resolve, ms));

/**
 * Checks a background Job until it has finished (succeeded or failed) and returns it.
 * Throws if it is still running after `timeoutMs`; the Job itself keeps going.
 */
export async function waitForJob(
  fetchJob: () => Promise<Job>,
  {
    onProgress,
    intervalMs = 1500,
    timeoutMs = 5 * 60_000,
    sleep = wait,
  }: WaitOptions = {},
): Promise<Job> {
  for (let waited = 0; ; waited += intervalMs) {
    const job = await fetchJob();
    onProgress?.(job);
    if (job.state === "succeeded" || job.state === "failed") {
      return job;
    }
    if (waited >= timeoutMs) {
      throw new Error("The job is taking too long. Try again later.");
    }
    await sleep(intervalMs);
  }
}

/**
 * A sentence for the user about a Job's error code (codes never contain document text).
 * Every code the API can store must have a case here: `api/tests/export/test_export_contract.py`
 * fails otherwise. Unknown codes still get the fallback.
 */
export function jobErrorMessage(code: string | null): string {
  switch (code) {
    case "render_failed":
    case "render_output_invalid":
      return "The export could not be rendered.";
    case "render_timeout":
      return "The export took too long and was stopped.";
    case "render_too_large":
      return "The export is too large to store.";
    case "format_check_failed":
      return "This version did not pass the safety check, so it was not exported.";
    case "quarto_missing":
      return "The export tool (Quarto) is not installed on the server.";
    case "pandoc_missing":
      return "The document checker (Pandoc) is not installed on the server.";
    case "internal_error":
      return "Something went wrong on the server.";
    case "user_gone":
      return "The person who started this job no longer has access.";
    case "version_not_found":
      return "This version no longer exists.";
    case "template_missing":
    case "template_not_allowed":
      return "This document's company template is not available.";
    case "worker_lost":
      return "The job stopped unexpectedly.";
    case "counterpart_not_found":
      return "The counterpart picked for this meeting no longer exists.";
    case "fireflies_not_configured":
      return "Fireflies isn't set up yet: the API key is missing.";
    case "fireflies_rejected_key":
      return "Fireflies refused the API key.";
    case "fireflies_unavailable":
      return "Fireflies isn't responding right now. Try again shortly.";
    case "fireflies_not_found":
      return "Fireflies has no meeting with this id.";
    case "fireflies_empty_transcript":
      return "Fireflies has no transcript for this meeting yet.";
    case "fireflies_bad_transcript":
      return "Fireflies returned a transcript Quorum could not read.";
    case "fireflies_error":
      return "Fireflies returned an error. Try again.";
    case "too_long":
      return "The transcript is too long to process.";
    case "not_english":
      return "Not processed: Quorum handles meetings in English only.";
    // Generate (M7)
    case "draft_not_empty":
      return "Generate only fills an empty draft, so nothing was changed.";
    case "not_a_draft":
      return "This version is no longer a draft.";
    case "not_author":
      return "Only the author of this draft can generate it.";
    case "head_moved":
      return "The draft changed while it was being generated, so nothing was saved.";
    case "no_requirements":
      return "This tender has no requirements to answer yet.";
    case "outline_missing":
      return "There is no outline for this kind of document.";
    case "model_not_configured":
      return "The AI model is not set up on the server.";
    case "model_timeout":
      return "The AI model took too long to answer.";
    case "model_refused":
      return "The AI model did not give a usable answer.";
    case "model_unavailable":
      return "The AI model could not be reached.";
    case "format_problems":
      return "The generated text did not pass the safety check, so nothing was saved.";
    case "requirements_unavailable":
      return "RFP requirements are not available yet.";
    // RFP requirements (M6)
    case "set_missing":
      return "This requirement list no longer exists.";
    case "rfp_missing":
      return "The uploaded RFP file is missing on the server. Upload it again.";
    case "rfp_not_pdf":
      return "This file isn't a readable PDF.";
    case "rfp_not_docx":
      return "This file isn't a readable Word document.";
    case "rfp_unsupported_type":
      return "Upload the RFP as a PDF or a Word (DOCX) file.";
    case "rfp_no_text_layer":
      return "This PDF is a scan with no text to read.";
    case "rfp_too_large":
      return "The RFP is too large (over 500 pages or 50 MB).";
    case "memory_unavailable":
      return "Company evidence (Memory) is not available yet.";
    case "checker_unavailable":
      return "The claim checker is not available yet.";
    default:
      return "The job failed.";
  }
}
