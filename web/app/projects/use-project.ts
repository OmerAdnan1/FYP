"use client";

import { useEffect, useState } from "react";

import { currentUser, type User } from "@/lib/api";
import { getProject } from "@/lib/projects/source";
import type { Project } from "@/lib/projects/types";

export type ProjectLoadState =
  "loading" | "ready" | "logged-out" | "not-found" | "error";

/** Loads the current user and one project, for the overview and the step pages. */
export function useProject(projectId: string) {
  const [state, setState] = useState<ProjectLoadState>("loading");
  const [me, setMe] = useState<User | null>(null);
  const [project, setProject] = useState<Project | null>(null);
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
        const result = await getProject(user, projectId);
        if (!current) return;
        setMe(user);
        if (!result) {
          setState("not-found");
          return;
        }
        setProject(result.data);
        setDemo(result.demo);
        setState("ready");
      } catch {
        if (current) setState("error");
      }
    }
    load();
    return () => {
      current = false;
    };
  }, [projectId]);

  return { state, me, project, demo };
}
