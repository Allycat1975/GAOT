import { mkdirSync, mkdtempSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { describe, expect, it, vi } from "vitest";
import { createHttpObservationCapture, ObservationCaptureRefusal, type ObservationFetch } from "../mycelium/observation-capture.js";
import { checkObservationUrl, redactObservationUrl } from "../mycelium/observation-url.js";
import { observeRunDirectory, RunObservationError, toObservationRecord } from "../mycelium/run-observer.js";

/**
 * The capture surface a bot uses: the outbound fetch's redirect policy and the
 * run-directory observer. Both are asserted on consequences — how many hops were
 * fetched, which artefacts exist — rather than on shapes.
 */

function response(status: number, body: string, headers: Record<string, string> = {}, url = "") {
  return {
    status,
    headers: { get: (name: string) => headers[name.toLowerCase()] ?? null },
    text: async () => body,
    url,
  };
}

describe("createHttpObservationCapture", () => {
  it("never follows a redirect to a non-allowlisted host, and never fetches the target", async () => {
    const fetchImpl = vi.fn<ObservationFetch>(async () =>
      response(302, "", { location: "https://example.com/elsewhere" }));
    const capture = createHttpObservationCapture({ fetchImpl });

    await expect(capture.capture({ url: "http://127.0.0.1:3200/run/abc" }))
      .rejects.toMatchObject({ code: "observation_redirect_not_allowed:example.com" });
    // One hop, refused: the off-allowlist target is never requested.
    expect(fetchImpl).toHaveBeenCalledTimes(1);
  });

  it("follows an allowed redirect and reports the URL it actually loaded", async () => {
    const fetchImpl = vi.fn<ObservationFetch>(async (input: string) =>
      input.endsWith("/start")
        ? response(302, "", { location: "/final" }, input)
        : response(200, "<html><head><title>Run report</title></head><body>ok</body></html>", {}, input));
    const capture = createHttpObservationCapture({ fetchImpl });

    const captured = await capture.capture({ url: "http://127.0.0.1:3200/start" });
    expect(fetchImpl).toHaveBeenCalledTimes(2);
    expect(captured.url).toBe("http://127.0.0.1:3200/final");
    expect(captured.statusCode).toBe(200);
    expect(captured.title).toBe("Run report");
    expect(captured.artifacts[0]).toMatchObject({ kind: "document", uri: "http://127.0.0.1:3200/final" });
    expect(captured.artifacts[0]?.contentHash).toMatch(/^sha256:[0-9a-f]{64}$/);
  });

  it("refuses a transport that silently lands on a foreign host", async () => {
    // A transport that followed redirects itself would report the foreign URL;
    // the port re-checks it rather than trusting the transport.
    const fetchImpl = vi.fn<ObservationFetch>(async () =>
      response(200, "<title>x</title>", {}, "https://evil.example/page"));
    const capture = createHttpObservationCapture({ fetchImpl });

    await expect(capture.capture({ url: "http://127.0.0.1:3200/run" }))
      .rejects.toBeInstanceOf(ObservationCaptureRefusal);
  });
});

describe("observation URL policy", () => {
  it("refuses credentials rather than stripping them", () => {
    expect(checkObservationUrl("http://user:pass@127.0.0.1:3200/x")).toEqual({
      ok: false,
      code: "observation_url_credentials_refused",
    });
  });

  it("allows loopback and allowlisted hosts only", () => {
    expect(checkObservationUrl("http://localhost:3200/x").ok).toBe(true);
    expect(checkObservationUrl("http://127.0.0.1:3200/x").ok).toBe(true);
    expect(checkObservationUrl("https://run.internal/x", { allowedHosts: ["run.internal"] }).ok).toBe(true);
    expect(checkObservationUrl("https://example.com/x")).toEqual({
      ok: false,
      code: "observation_url_host_not_allowlisted:example.com",
    });
  });

  it("refuses non-http schemes", () => {
    expect(checkObservationUrl("file:///etc/passwd")).toEqual({
      ok: false,
      code: "observation_url_unsupported_scheme",
    });
  });

  it("redacts stored credentials but keeps the locator", () => {
    const redacted = redactObservationUrl("http://u:p@127.0.0.1:3200/x?token=abc&page=2");
    expect(redacted).not.toContain("u:p@");
    expect(redacted).not.toContain("abc");
    expect(redacted).toContain("page=2");
  });
});

describe("observeRunDirectory", () => {
  function runDir(files: Record<string, string>): string {
    const root = mkdtempSync(path.join(tmpdir(), "gaot-run-"));
    for (const [relative, content] of Object.entries(files)) {
      const target = path.join(root, ...relative.split("/"));
      mkdirSync(path.dirname(target), { recursive: true });
      writeFileSync(target, content);
    }
    return root;
  }

  it("captures exactly the files present, with real hashes", () => {
    const root = runDir({ "run.log": "hello\n", "nested/result.json": "{\"ok\":true}" });
    const observation = observeRunDirectory(root, { correlationId: "corr-1", now: () => new Date("2026-10-27T10:03:11.000Z") });

    expect(observation.capturedAt).toBe("2026-10-27T10:03:11.000Z");
    expect(observation.statusCode).toBe(200);
    expect(observation.correlationId).toBe("corr-1");
    expect(observation.artifacts.map((artifact) => artifact.uri)).toEqual([
      "gaot:run-artifact:nested/result.json",
      "gaot:run-artifact:run.log",
    ]);
    // Every artefact names a file that was actually read.
    for (const artifact of observation.artifacts) {
      expect(artifact.contentHash).toMatch(/^sha256:[0-9a-f]{64}$/);
      expect(artifact.bytes).toBeGreaterThan(0);
    }
    expect(observation.unreadable).toEqual([]);
  });

  it("never invents an artefact for an empty directory", () => {
    const root = runDir({});
    const observation = observeRunDirectory(root);
    expect(observation.artifacts).toEqual([]);
    // An empty run is reported as empty, not padded with a placeholder.
    expect(observation.unreadable).toEqual([]);
  });

  it("refuses a directory it cannot read instead of returning an empty observation", () => {
    expect(() => observeRunDirectory(path.join(tmpdir(), "gaot-does-not-exist-xyz")))
      .toThrow(RunObservationError);
  });

  it("trims the payload to the record shape the observation table stores", () => {
    const root = runDir({ "run.log": "hello\n" });
    const record = toObservationRecord(observeRunDirectory(root, { correlationId: "corr-1" }));
    expect(record.artifacts[0]).toEqual({
      kind: "log",
      uri: "gaot:run-artifact:run.log",
      contentHash: record.artifacts[0]!.contentHash,
    });
    expect(record.artifacts[0]).not.toHaveProperty("bytes");
  });
});
