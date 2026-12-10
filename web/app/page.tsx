import { redirect } from "next/navigation";

/** Every document starts as a project, so the home page is the projects list. */
export default function Home() {
  redirect("/projects");
}
