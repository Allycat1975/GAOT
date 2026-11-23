import { isLoopbackHost } from "../url-utils.js";

/**
 * URL policy for an observation.
 *
 * An observation fetches a URL on the caller's behalf, which makes the URL part
 * of GAOT's attack surface. Three rules, each a named refusal:
 *
 *  1. `http`/`https` only — a `file:`, `data:` or `javascript:` URL is not
 *     something to "look at".
 *  2. No credentials in the URL. Userinfo in a URL is a credential in a log
 *     line; it is refused rather than stripped, because a caller who sent one
 *     believes it will be used.
 *  3. The host must be loopback or explicitly allowlisted — the observation
 *     surface must not become a general egress proxy to the internet.
 *
 * `redactObservationUrl` then runs on anything GAOT stores, so a URL that
 * somehow carries material (a signed query string, an `access_token`) is stored
 * without it even though the fetch used the real value.
 */

export interface ObservationUrlPolicy {
  /** Extra hosts (beyond loopback) GAOT may observe. Exact hostname match. */
  allowedHosts?: readonly string[];
}

export type ObservationUrlCheck =
  | { ok: true; url: URL }
  | { ok: false; code: string };

/** Query parameters that carry a credential rather than a locator. */
const SECRET_QUERY_KEYS = new Set([
  "access_token",
  "accesstoken",
  "api_key",
  "apikey",
  "auth",
  "authorization",
  "code",
  "credential",
  "id_token",
  "key",
  "password",
  "secret",
  "sig",
  "signature",
  "token",
]);

export function checkObservationUrl(raw: string, policy: ObservationUrlPolicy = {}): ObservationUrlCheck {
  let url: URL;
  try {
    url = new URL(raw);
  } catch {
    return { ok: false, code: "observation_url_invalid" };
  }
  if (url.protocol !== "http:" && url.protocol !== "https:") {
    return { ok: false, code: "observation_url_unsupported_scheme" };
  }
  if (url.username !== "" || url.password !== "") {
    // Refused, not stripped: the caller believes these will be used.
    return { ok: false, code: "observation_url_credentials_refused" };
  }
  if (!hostAllowed(url, policy)) {
    return { ok: false, code: `observation_url_host_not_allowlisted:${url.hostname}` };
  }
  return { ok: true, url };
}

export function hostAllowed(url: URL, policy: ObservationUrlPolicy = {}): boolean {
  const host = url.hostname.toLowerCase();
  if (isLoopbackHost(host)) return true;
  const allowed = (policy.allowedHosts ?? []).map((entry) => entry.trim().toLowerCase());
  return allowed.includes(host);
}

/**
 * Store-side redaction. Removes userinfo and any credential-bearing query
 * parameter, keeping everything that locates the page.
 */
export function redactObservationUrl(raw: string): string {
  let url: URL;
  try {
    url = new URL(raw);
  } catch {
    return raw;
  }
  url.username = "";
  url.password = "";
  for (const key of [...url.searchParams.keys()]) {
    if (SECRET_QUERY_KEYS.has(key.toLowerCase())) {
      url.searchParams.set(key, "REDACTED");
    }
  }
  return url.toString();
}

/** Does a redirect target stay inside the policy? Named refusal, never a silent follow. */
export function checkRedirectTarget(location: string | null, from: URL, policy: ObservationUrlPolicy): ObservationUrlCheck {
  if (!location) return { ok: false, code: "observation_redirect_without_location" };
  let next: URL;
  try {
    next = new URL(location, from);
  } catch {
    return { ok: false, code: "observation_url_invalid" };
  }
  const checked = checkObservationUrl(next.toString(), policy);
  if (!checked.ok) {
    // The hop is refused by its own reason, but the caller needs to know it was
    // a redirect rather than the requested URL that broke the rule.
    return { ok: false, code: `observation_redirect_not_allowed:${next.hostname}` };
  }
  return checked;
}
