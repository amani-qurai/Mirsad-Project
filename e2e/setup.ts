import { randomBytes } from "node:crypto";
import { manage } from "./stack";

// Before any browser opens: the two accounts, and two weeks of synthetic files for the
// figures to compare against. The password is made for this run and never written down
// (NN-11, D-030); tests read it from the environment this sets.
export default async function setup(): Promise<void> {
  const password = process.env.E2E_PASSWORD ?? randomBytes(18).toString("base64url");
  process.env.E2E_PASSWORD = password;
  const twice = `${password}\n${password}\n`;

  for (const [username, role, name] of [["rania", "resolver", "رانيا"], ["suha", "owner", "سهى"]]) {
    try {
      manage(["create-user", username, "--role", role, "--name", name], twice);
    } catch {
      manage(["set-password", username], twice);
    }
  }

  try {
    manage(["seed", "--last-week", SEEDED_UNTIL, "--weeks", "2"]);
  } catch (error) {
    throw new Error(
      "The end-to-end tests need an empty stack: they upload files a second run would find "
        + "already there. Run `make e2e`, which starts one and removes it afterwards.",
      { cause: error },
    );
  }
}

/** The seed's last week. The tests upload the week after it. */
export const SEEDED_UNTIL = "2026-11-21";
