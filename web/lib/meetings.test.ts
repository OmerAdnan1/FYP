import { describe, expect, it } from "vitest";

import { ApiError, type MeetingState } from "./api";
import type { Job } from "./jobs";
import {
  formatHeldAt,
  formatOffset,
  importMeeting,
  localInputToIso,
  SOURCE_LABELS,
  STATE_LABELS,
  uploadMeeting,
} from "./meetings";

const job = (
  state: string,
  result: Job["result"] = null,
  error_code: string | null = null,
): Job => ({
  id: "j1",
  kind: "meeting_import",
  state,
  attempts: 1,
  error_code,
  result,
});

const noSleep = async () => {};
const finished = (meetingId: string, alreadyImported: boolean) =>
  job("succeeded", {
    meeting_id: meetingId,
    already_imported: alreadyImported,
  });

describe("importMeeting", () => {
  it("waits for the Job and says Imported", async () => {
    const checks = [job("queued"), job("running"), finished("m1", false)];
    let calls = 0;

    const outcome = await importMeeting(
      async () => job("queued"),
      async () => checks[calls++],
      { sleep: noSleep },
    );

    expect(outcome).toEqual({
      ok: true,
      meetingId: "m1",
      message: "Imported.",
    });
    expect(calls).toBe(3);
  });

  it("says when the meeting was already in Quorum", async () => {
    const outcome = await importMeeting(
      async () => finished("m1", true),
      async () => finished("m1", true),
      { sleep: noSleep },
    );

    expect(outcome).toEqual({
      ok: true,
      meetingId: "m1",
      message: "Already in Quorum.",
    });
  });

  it("explains a failed Job with its error code", async () => {
    const outcome = await importMeeting(
      async () => job("queued"),
      async () => job("failed", null, "not_english"),
      { sleep: noSleep },
    );

    expect(outcome).toEqual({
      ok: false,
      message: "Not processed: Quorum handles meetings in English only.",
    });
  });

  it("shows the API's message when the import is refused", async () => {
    const outcome = await importMeeting(
      async () => {
        throw new ApiError(404, "Counterpart not found.");
      },
      async () => job("queued"),
    );

    expect(outcome).toEqual({ ok: false, message: "Counterpart not found." });
  });

  it("says so when the Job takes too long", async () => {
    const outcome = await importMeeting(
      async () => job("queued"),
      async () => job("queued"),
      { sleep: noSleep, intervalMs: 10, timeoutMs: 20 },
    );

    expect(outcome).toEqual({
      ok: false,
      message: "The job is taking too long. Try again later.",
    });
  });

  it("never shows a raw error that isn't an Error", async () => {
    const outcome = await importMeeting(
      async () => {
        throw "socket closed";
      },
      async () => job("queued"),
    );

    expect(outcome).toEqual({ ok: false, message: "The import failed." });
  });
});

describe("uploadMeeting", () => {
  it("says Uploaded for a new meeting", async () => {
    const outcome = await uploadMeeting(async () => ({
      meeting_id: "m2",
      already_imported: false,
    }));

    expect(outcome).toEqual({
      ok: true,
      meetingId: "m2",
      message: "Uploaded.",
    });
  });

  it("says when the same transcript is already in Quorum", async () => {
    const outcome = await uploadMeeting(async () => ({
      meeting_id: "m1",
      already_imported: true,
    }));

    expect(outcome).toEqual({
      ok: true,
      meetingId: "m1",
      message: "Already in Quorum.",
    });
  });

  it("shows why a file was refused", async () => {
    const outcome = await uploadMeeting(async () => {
      throw new ApiError(422, "Caption 3 has a time Quorum can't read.");
    });

    expect(outcome).toEqual({
      ok: false,
      message: "Caption 3 has a time Quorum can't read.",
    });
  });
});

describe("labels and times", () => {
  it("has a label for every meeting state", () => {
    const states: MeetingState[] = [
      "imported",
      "transcript_checked",
      "extracted",
      "draft",
      "in_review",
      "approved",
      "rejected",
    ];

    expect(states.map((state) => STATE_LABELS[state])).not.toContain(undefined);
    expect(SOURCE_LABELS).toEqual({ fireflies: "Fireflies", upload: "Upload" });
  });

  it("shows when a meeting was held", () => {
    expect(formatHeldAt("2026-12-01T10:00:00Z", "UTC")).toBe(
      "1 Dec 2026, 10:00",
    );
  });

  it("shows a time in the call as minutes, or hours for long calls", () => {
    expect(formatOffset(2_100)).toBe("00:02");
    expect(formatOffset(62_500)).toBe("01:02");
    expect(formatOffset(3_723_000)).toBe("1:02:03");
  });

  it("turns the date picker's local time into a full timestamp", () => {
    const iso = localInputToIso("2026-12-01T10:00");

    expect(iso).not.toBeNull();
    expect(new Date(iso!).getTime()).toBe(
      new Date("2026-12-01T10:00").getTime(),
    );
    expect(localInputToIso("")).toBeNull();
  });
});
