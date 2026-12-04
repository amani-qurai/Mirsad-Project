import type { ReactNode } from "react";

// <html> lives in app/[locale]/layout.tsx, where the locale is known, so lang and dir
// are set once on the document root from the request's locale (NN-3).
export default function RootLayout({ children }: { children: ReactNode }) {
  return children;
}
