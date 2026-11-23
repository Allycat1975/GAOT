import { createHash } from "node:crypto";
import { checkObservationUrl, checkRedirectTarget, redactObservationUrl, type ObservationUrlPolicy } from "./observation-url.js";

/**
 * The outbound fetch that makes an observation an observation.
 *
 * One call, no caller-supplied result. `POST .../observations` hands this port a
 * URL; whatever this port returns is the only thing GAOT may store. When no port
 * is configured (`null` in the route deps) the route refuses rather than
 * echoing the request: silence is not an observation.
 */
export interface ObservationArtifact {
  kind: string;
  uri: string;
  contentHash?: string;
}

export interface CapturedObservation {
  /** The URL that was actually loaded — the final hop, after allowed redirects. */
  url: string;
  title: string | null;
  statusCode: number;
  artifacts: ObservationArtifact[];
}

export interface ObservationCapturePort {
  capture(input: { url: string }): Promise<CapturedObservation>;
}

export type ObservationFetch = (input: string, init: {
  redirect: "manual";
  signal: AbortSignal;
  headers: Record<string, string>;
}) => Promise<{
  status: number;
  headers: { get(name: string): string | null };
  text(): Promise<string>;
  url: string;
}>;

export interface HttpObservationCaptureOptions {
  fetchImpl?: ObservationFetch;
  /** Redirects are followed only to hosts the policy allows; this bounds the chain. */
  maxRedirects?: number;
  timeoutMs?: number;
  policy?: ObservationUrlPolicy;
}

const TITLE_RE = /<title[^>]*>([\s\S]*?)<\/title>/i;

/**
 * A minimal, deliberate HTML observer: one GET per hop, redirects validated
 * rather than followed blindly, and a content hash so the artefact reference
 * cannot be forged later.
 */
export function createHttpObservationCapture(options: HttpObservationCaptureOptions = {}): ObservationCapturePort {
  const policy = options.policy ?? {};
  const maxRedirects = options.maxRedirects ?? 3;
  const timeoutMs = options.timeoutMs ?? 10_000;
  const doFetch = options.fetchImpl ?? (globalThis.fetch as unknown as ObservationFetch);

  return {
    async capture({ url }) {
      const first = checkObservationUrl(url, policy);
      if (!first.ok) throw new ObservationCaptureRefusal(first.code);
      if (typeof doFetch !== "function") {
        throw new ObservationCaptureRefusal("observation_capture_unconfigured");
      }

      let current = first.url;
      for (let hop = 0; hop <= maxRedirects; hop += 1) {
        const controller = new AbortController();
        const timer = setTimeout(() => controller.abort(), timeoutMs);
        let response;
        try {
          response = await doFetch(current.toString(), {
            redirect: "manual",
            signal: controller.signal,
            headers: { accept: "text/html,application/xhtml+xml,text/plain;q=0.9,*/*;q=0.1" },
          });
        } finally {
          clearTimeout(timer);
        }

        if (response.status >= 300 && response.status < 400) {
          // Never followed blindly: a redirect to a non-allowlisted host is a
          // refusal, not a fetch.
          const next = checkRedirectTarget(response.headers.get("location"), current, policy);
          if (!next.ok) throw new ObservationCaptureRefusal(next.code);
          current = next.url;
          continue;
        }

        const body = await response.text();
        const finalUrl = response.url && response.url !== "" ? response.url : current.toString();
        // The URL the fetch reports must also satisfy the policy: a transport
        // that silently followed a redirect cannot smuggle a foreign host in.
        const verified = checkObservationUrl(finalUrl, policy);
        if (!verified.ok) throw new ObservationCaptureRefusal(`observation_redirect_not_allowed:${new URL(finalUrl).hostname}`);

        return {
          url: redactObservationUrl(verified.url.toString()),
          title: extractTitle(body),
          statusCode: response.status,
          artifacts: [{
            kind: "document",
            uri: redactObservationUrl(verified.url.toString()),
            contentHash: `sha256:${createHash("sha256").update(body, "utf8").digest("hex")}`,
          }],
        };
      }
      throw new ObservationCaptureRefusal("observation_redirect_limit_exceeded");
    },
  };
}

/** A named refusal from the capture port; the route maps it to a 4xx/502 body. */
export class ObservationCaptureRefusal extends Error {
  constructor(readonly code: string) {
    super(code);
    this.name = "ObservationCaptureRefusal";
  }
}

function extractTitle(body: string): string | null {
  const match = TITLE_RE.exec(body);
  if (!match) return null;
  const text = match[1]!
    .replace(/<[^>]*>/g, " ")
    .replace(/\s+/g, " ")
    .trim();
  return text.length > 0 ? text.slice(0, 300) : null;
}
