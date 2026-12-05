import { describe, expect, it } from "vitest";
// @ts-expect-error: a plain .mjs config, read for its exported headers only
import { SECURITY_HEADERS } from "../next.config.mjs";

// M-026: the headers every page and /api response carries.
describe("security headers", () => {
  const byName = Object.fromEntries((SECURITY_HEADERS as { key: string; value: string }[]).map((h) => [h.key, h.value]));

  it("forbid framing by another site, in both the old and the new way", () => {
    expect(byName["X-Frame-Options"]).toBe("DENY");
    expect(byName["Content-Security-Policy"]).toContain("frame-ancestors 'none'");
  });

  it("stop type guessing, keep the referrer at home, and refuse unused browser features", () => {
    expect(byName["X-Content-Type-Options"]).toBe("nosniff");
    expect(byName["Referrer-Policy"]).toBe("same-origin");
    expect(byName["Permissions-Policy"]).toContain("camera=()");
  });
});
