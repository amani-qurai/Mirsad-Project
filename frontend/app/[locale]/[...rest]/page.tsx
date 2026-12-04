import { notFound } from "next/navigation";

// Any unknown path under /ar or /en gets the translated not-found page.
export default function CatchAll() {
  notFound();
}
