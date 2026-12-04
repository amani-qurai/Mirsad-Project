import createMiddleware from "next-intl/middleware";
import { routing } from "./src/i18n/routing";

export default createMiddleware(routing);

// Everything except the health probe, Next's own files and static files.
export const config = {
  matcher: ["/((?!health|_next|_vercel|.*\\..*).*)"],
};
