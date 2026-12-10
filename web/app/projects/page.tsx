"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { AppHeader } from "@/components/ui/app-header";
import { buttonClassName } from "@/components/ui/button";
import { DemoNotice } from "@/components/ui/demo-notice";
import { currentUser, type User } from "@/lib/api";
import { listProjects } from "@/lib/projects/source";
import { resumeProject } from "@/lib/projects/stages";
import type { Project } from "@/lib/projects/types";

import { ProjectsTable } from "./projects-table";
import { ResumeCard } from "./resume-card";

type LoadState = "loading" | "ready" | "logged-out" | "error";

/** The projects list (mockup p1): every document starts as a project. */
export default function ProjectsPage() {
  const [state, setState] = useState<LoadState>("loading");
  const [me, setMe] = useState<User | null>(null);
  const [projects, setProjects] = useState<Project[]>([]);
  const [demo, setDemo] = useState(false);

  useEffect(() => {
    // Ignore a load that finishes after the page was left (see the login page).
    let current = true;
    async function load() {
      try {
        const user = await currentUser();
        if (!user) {
          if (current) setState("logged-out");
          return;
        }
        const result = await listProjects(user);
        if (current) {
          setMe(user);
          setProjects(result.projects);
          setDemo(result.demo);
          setState("ready");
        }
      } catch {
        if (current) setState("error");
      }
    }
    load();
    return () => {
      current = false;
    };
  }, []);

  const resume = resumeProject(projects);

  return (
    <>
      <AppHeader orgName={me?.org_name} userName={me?.name} />
      <main className="mx-auto max-w-5xl px-6 py-10">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <h1 className="text-3xl font-semibold">Projects</h1>
            <p className="mt-1 text-gray-600">
              Every document starts as a project. Pick one up or start a new
              one.
            </p>
          </div>
          {me?.role === "author" && (
            <div className="flex items-center gap-3">
              {demo && (
                <Link href="/projects/new" className={buttonClassName("link")}>
                  Try the guided brief (demo)
                </Link>
              )}
              {/* The guided Brief has no backend yet, so a real project still
                  starts from the documents form (plan #42). */}
              <Link href="/documents" className={buttonClassName("primary")}>
                <span aria-hidden="true">+</span> New project
              </Link>
            </div>
          )}
        </div>

        {state === "loading" && <p className="mt-8">Loading projects…</p>}
        {state === "error" && (
          <p role="alert" className="mt-8 text-red-700">
            Could not load projects. Check that the API is running.
          </p>
        )}
        {state === "logged-out" && (
          <p className="mt-8">
            You are not logged in.{" "}
            <Link href="/login" className="underline">
              Log in
            </Link>{" "}
            first.
          </p>
        )}

        {state === "ready" && (
          <div className="mt-6 space-y-6">
            {demo && (
              <DemoNotice>
                Projects marked Demo are examples. Projects without the mark are
                your organization&apos;s real documents.
              </DemoNotice>
            )}
            {resume && <ResumeCard project={resume} />}
            <ProjectsTable projects={projects} />
          </div>
        )}
      </main>
    </>
  );
}
