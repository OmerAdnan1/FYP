"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import { AppHeader } from "@/components/ui/app-header";
import {
  api,
  currentUser,
  type Counterpart,
  type MeetingSummary,
  type User,
} from "@/lib/api";

import { CounterpartsCard } from "./counterpart-form";
import { MeetingList } from "./meeting-list";
import { SyncPanel } from "./sync-panel";
import { Message, PAGE_CLASS } from "./ui";
import { UploadForm } from "./upload-form";

type LoadState = "loading" | "ready" | "logged-out" | "error";

/** The organization's meetings, with Sync now, Upload and Add counterpart. */
export default function MeetingsPage() {
  const [me, setMe] = useState<User | null>(null);
  const [meetings, setMeetings] = useState<MeetingSummary[]>([]);
  const [counterparts, setCounterparts] = useState<Counterpart[]>([]);
  const [state, setState] = useState<LoadState>("loading");

  const loadMeetings = useCallback(async () => {
    setMeetings(await api<MeetingSummary[]>("/meetings"));
  }, []);

  useEffect(() => {
    async function load() {
      try {
        const user = await currentUser();
        if (!user) {
          setState("logged-out");
          return;
        }
        setMe(user);
        const [, loadedCounterparts] = await Promise.all([
          loadMeetings(),
          api<Counterpart[]>("/counterparts"),
        ]);
        setCounterparts(loadedCounterparts);
        setState("ready");
      } catch {
        setState("error");
      }
    }
    load();
  }, [loadMeetings]);

  async function refreshMeetings() {
    try {
      await loadMeetings();
    } catch {
      setState("error");
    }
  }

  function addCounterpart(counterpart: Counterpart) {
    setCounterparts((current) =>
      [...current, counterpart].sort((a, b) => a.name.localeCompare(b.name)),
    );
  }

  return (
    <>
      <AppHeader active="meetings" orgName={me?.org_name} userName={me?.name} />
      <main className={PAGE_CLASS}>
        <h1 className="text-3xl font-semibold">Meetings</h1>
        <p className="mt-1 text-gray-600">
          Bring in calls from Fireflies or upload a transcript, then open a
          meeting to read it.
        </p>

        <div className="mt-6">
          {state === "loading" && (
            <p className="text-sm text-gray-600">Loading meetings…</p>
          )}
          {state === "error" && (
            <Message kind="error">
              Could not load meetings. Check that the API is running.
            </Message>
          )}
          {state === "logged-out" && (
            <Message kind="info">
              You are not logged in.{" "}
              <Link href="/login" className="font-medium underline">
                Log in
              </Link>{" "}
              first.
            </Message>
          )}
        </div>

        {state === "ready" && (
          <div className="space-y-6">
            <div className="grid gap-6 lg:grid-cols-2">
              <SyncPanel
                counterparts={counterparts}
                onImported={refreshMeetings}
              />
              <UploadForm
                counterparts={counterparts}
                onUploaded={refreshMeetings}
              />
            </div>
            <div className="grid items-start gap-6 lg:grid-cols-3">
              <div className="lg:col-span-2">
                <MeetingList meetings={meetings} />
              </div>
              <CounterpartsCard
                counterparts={counterparts}
                onAdded={addCounterpart}
              />
            </div>
          </div>
        )}
      </main>
    </>
  );
}
