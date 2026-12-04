// Uploads as the API describes them (GET /uploads/{id}, D-026).

import { apiSend } from "./client";

export type Branch = { code: string; name: string };

export type UploadStatus = "received" | "processing" | "read" | "failed";

export type Upload = {
  id: number;
  branch: string;
  file_name: string;
  status: UploadStatus;
  duplicate_of: number | null;
  unverified: boolean;
  period: { start: string | null; end: string | null };
  rows: { rows_in: number; rows_kept: number; rows_rejected: number; rows_held: number; rows_in_totals: number };
  total_amount: string;
  file_findings: { code: string; severity: string; context: Record<string, string | number>; current: boolean }[];
};

export function finished(upload: Upload): boolean {
  return upload.status === "read" || upload.status === "failed";
}

type Wait = (ms: number) => Promise<void>;
const sleep: Wait = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

/** Asks after a stored file until it has been read (or failed). Gives up after about two
 * minutes and returns null: the file is kept either way, and the report will show it. */
export async function readUntilDone(id: number, wait: Wait = sleep, tries = 80): Promise<Upload | null> {
  for (let i = 0; i < tries; i++) {
    const result = await apiSend<Upload>("GET", `/uploads/${id}`);
    if (result.ok && finished(result.data)) return result.data;
    await wait(1500);
  }
  return null;
}
