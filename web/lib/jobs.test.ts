import { describe, expect, it } from "vitest";

import { type Job, jobErrorMessage, waitForJob } from "./jobs";

const job = (state: string, error_code: string | null = null): Job => ({
  id: "j1",
  kind: "render",
  state,
  attempts: 1,
  error_code,
  result: state === "succeeded" ? { render_output_id: "r1" } : null,
});

/** A fetchJob that returns the given Jobs in order. */
function sequence(...jobs: Job[]) {
  let calls = 0;
  return {
    fetchJob: async () => jobs[Math.min(calls++, jobs.length - 1)],
    calls: () => calls,
  };
}

const noSleep = async () => {};

describe("waitForJob", () => {
  it("checks until the Job succeeds and reports each check", async () => {
    const jobs = sequence(
      job("queued"),
      job("queued", "render_failed"),
      job("succeeded"),
    );
    const seen: string[] = [];

    const done = await waitForJob(jobs.fetchJob, {
      sleep: noSleep,
      onProgress: (j) => seen.push(`${j.state}:${j.error_code}`),
    });

    expect(done.result).toEqual({ render_output_id: "r1" });
    expect(seen).toEqual([
      "queued:null",
      "queued:render_failed",
      "succeeded:null",
    ]);
  });

  it("returns a failed Job instead of throwing", async () => {
    const done = await waitForJob(
      sequence(job("failed", "quarto_missing")).fetchJob,
      { sleep: noSleep },
    );

    expect(done.state).toBe("failed");
  });

  it("gives up after the timeout", async () => {
    const jobs = sequence(job("running"));

    await expect(
      waitForJob(jobs.fetchJob, {
        sleep: noSleep,
        intervalMs: 1000,
        timeoutMs: 3000,
      }),
    ).rejects.toThrow("taking too long");
    expect(jobs.calls()).toBe(4);
  });
});

describe("jobErrorMessage", () => {
  it("explains known codes and has a fallback", () => {
    expect(jobErrorMessage("quarto_missing")).toContain("Quarto");
    expect(jobErrorMessage("something_new")).toBe("The job failed.");
  });

  it.each([
    ["render_timeout", "took too long"],
    ["render_output_invalid", "could not be rendered"],
    ["render_too_large", "too large"],
    ["format_check_failed", "safety check"],
    ["pandoc_missing", "Pandoc"],
    ["internal_error", "went wrong"],
    ["user_gone", "no longer has access"],
  ])("explains %s", (code, words) => {
    const message = jobErrorMessage(code);

    expect(message).toContain(words);
    expect(message).not.toBe("The job failed.");
  });
});
