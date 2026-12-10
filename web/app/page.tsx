import Link from "next/link";

export default function Home() {
  return (
    <main className="mx-auto max-w-2xl px-6 py-24">
      <h1 className="text-3xl font-semibold">Quorum</h1>
      <p className="mt-4 text-gray-600">
        Meeting and document intelligence. Memory, Documentation and Meeting are
        on the way.
      </p>
      <nav className="mt-8 flex gap-4">
        <Link href="/documents" className="underline">
          Documents
        </Link>
        <Link href="/meetings" className="underline">
          Meetings
        </Link>
        <Link href="/login" className="underline">
          Dev login
        </Link>
      </nav>
    </main>
  );
}
