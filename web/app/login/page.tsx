"use client";

import { useEffect, useState } from "react";

import { api, currentUser, type User } from "@/lib/api";

type LoadState = "loading" | "ready" | "error";

/** Dev login: pick a seeded Alpha or Beta user. Only works when the API has DEV_LOGIN=true. */
export default function LoginPage() {
  const [users, setUsers] = useState<User[]>([]);
  const [me, setMe] = useState<User | null>(null);
  const [state, setState] = useState<LoadState>("loading");
  const [message, setMessage] = useState("");

  useEffect(() => {
    // A load that finishes after this page was left (or after React ran the effect again)
    // must not overwrite newer state, such as the user just picked.
    let current = true;
    async function load() {
      try {
        const [loadedUsers, loadedMe] = await Promise.all([
          api<User[]>("/auth/dev-users"),
          currentUser(),
        ]);
        if (current) {
          setUsers(loadedUsers);
          setMe(loadedMe);
          setState("ready");
        }
      } catch {
        if (current) {
          setState("error");
        }
      }
    }
    load();
    return () => {
      current = false;
    };
  }, []);

  async function logIn(user: User) {
    setMessage("");
    try {
      setMe(
        await api<User>("/auth/dev-login", {
          method: "POST",
          body: JSON.stringify({ user_id: user.id }),
        }),
      );
    } catch {
      setMessage("Could not log in. Is the API running with DEV_LOGIN=true?");
    }
  }

  async function logOut() {
    await api<void>("/auth/logout", { method: "POST" });
    setMe(null);
  }

  return (
    <main className="mx-auto max-w-2xl px-6 py-16">
      <h1 className="text-2xl font-semibold">Dev login</h1>
      <p className="mt-2 text-sm text-gray-600">
        For local development and the demo only. Pick a synthetic user.
      </p>

      {state === "loading" && <p className="mt-8">Loading users…</p>}
      {state === "error" && (
        <p role="alert" className="mt-8 text-red-700">
          Could not load users. Check that the API is running with
          DEV_LOGIN=true and that the database is seeded.
        </p>
      )}

      {state === "ready" && (
        <>
          <section
            aria-label="Current user"
            className="mt-8 rounded border p-4"
          >
            {me ? (
              <div className="flex items-center justify-between gap-4">
                <p data-testid="current-user">
                  Logged in as <strong>{me.name}</strong> ({me.role},{" "}
                  {me.org_name})
                </p>
                <button
                  type="button"
                  onClick={logOut}
                  className="rounded border px-3 py-1 focus-visible:outline-2"
                >
                  Log out
                </button>
              </div>
            ) : (
              <p>Not logged in.</p>
            )}
          </section>

          {users.length === 0 ? (
            <p className="mt-8">
              No users yet. Run <code>uv run python -m app.auth.seed</code> in{" "}
              <code>api/</code>.
            </p>
          ) : (
            <ul className="mt-8 space-y-2">
              {users.map((user) => (
                <li key={user.id}>
                  <button
                    type="button"
                    onClick={() => logIn(user)}
                    aria-pressed={me?.id === user.id}
                    className="w-full rounded border px-4 py-3 text-left hover:bg-gray-50 focus-visible:outline-2"
                  >
                    <span className="font-medium">{user.name}</span>
                    <span className="ml-2 text-sm text-gray-600">
                      {user.org_name} · {user.role} · {user.email}
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          )}
          {message && (
            <p role="alert" className="mt-4 text-red-700">
              {message}
            </p>
          )}
        </>
      )}
    </main>
  );
}
