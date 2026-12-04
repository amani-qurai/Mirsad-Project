import { afterEach, describe, expect, it, vi } from "vitest";
import { readUntilDone, type UploadStatus } from "./uploads";

afterEach(() => vi.unstubAllGlobals());

function answer(status: UploadStatus) {
  return new Response(JSON.stringify({ id: 7, status }), {
    status: 200,
    headers: { "content-type": "application/json" },
  });
}

describe("waiting for a stored file to be read", () => {
  it("asks until the file is read, then returns what it said", async () => {
    const replies: UploadStatus[] = ["received", "processing", "read"];
    const fetchMock = vi.fn(async () => answer(replies.shift()!));
    vi.stubGlobal("fetch", fetchMock);
    const upload = await readUntilDone(7, async () => {});
    expect(upload?.status).toBe("read");
    expect(fetchMock).toHaveBeenCalledTimes(3);
    expect((fetchMock.mock.calls[0] as unknown as [string])[0]).toBe("/api/uploads/7");
  });

  it("stops at a failed read too: the file is kept, and the screen says so", async () => {
    vi.stubGlobal("fetch", async () => answer("failed"));
    expect((await readUntilDone(7, async () => {}))?.status).toBe("failed");
  });

  it("gives up after its tries and says nothing was decided, rather than waiting for ever", async () => {
    vi.stubGlobal("fetch", async () => answer("processing"));
    expect(await readUntilDone(7, async () => {}, 3)).toBeNull();
  });
});
