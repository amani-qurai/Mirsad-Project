import { IBM_Plex_Sans_Arabic } from "next/font/google";

// One family for both scripts, so Arabic and Latin sit on the same line at the same
// weight. Downloaded at build time and served from this site: no request to Google
// from the reader's browser.
export const plex = IBM_Plex_Sans_Arabic({
  subsets: ["arabic", "latin"],
  weight: ["400", "500", "600", "700"],
  display: "swap",
  variable: "--font-plex",
});
