/**
 * Free-text redaction at the read boundary.
 *
 * Escalation questions and answers are prose: an agent writes the former, a
 * human the latter. Both are free text that a caller pasted or typed, so both
 * can carry material that must never leave canonical — a bearer token, a
 * connection string with a password, a provider key. The projection is a
 * *read* path with no authority of its own, so the scrub happens here, on the
 * way out, and is applied to every free-text field before it is shaped.
 *
 * The discipline is deliberately pattern-based and conservative: no attempt is
 * made to judge whether a secret is "real", because a heuristic that decides a
 * secret is harmless is a heuristic that leaks. Only well-known credential
 * shapes are replaced, so ordinary prose survives unchanged.
 *
 * This is the same treatment ledger free text gets: a value crossing this
 * boundary is data a caller wrote, never a value canonical owns.
 */

/** The marker a redacted span is replaced with; stable so callers can detect it. */
export const REDACTION_MARKER = "[REDACTED]";

interface RedactionRule {
  /** Stable name, reported by `findRedactions` and asserted in tests. */
  readonly kind: string;
  readonly pattern: RegExp;
  readonly replacement: string;
}

/**
 * Order matters: a private key block is stripped before the `password=` rule
 * can mangle its header, and an `Authorization` header is stripped before the
 * generic token rule can leave half of it behind.
 */
const RULES: readonly RedactionRule[] = [
  {
    kind: "private_key",
    pattern: /-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z ]*PRIVATE KEY-----/g,
    replacement: "[REDACTED:private_key]",
  },
  {
    kind: "authorization_header",
    pattern: /\b(Bearer|Basic)\s+[A-Za-z0-9._~+/=-]{8,}/gi,
    replacement: "$1 [REDACTED]",
  },
  {
    kind: "connection_string_credentials",
    pattern: /\b([a-z][a-z0-9+.-]*:\/\/)[^\s/@]+:[^\s/@]+@/gi,
    replacement: "$1[REDACTED]@",
  },
  {
    kind: "jwt",
    pattern: /\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b/g,
    replacement: "[REDACTED:jwt]",
  },
  {
    kind: "provider_api_key",
    pattern: /\b(?:sk|rk|pk)-(?:live-|test-|proj-)?[A-Za-z0-9_-]{16,}/g,
    replacement: "[REDACTED:api_key]",
  },
  {
    kind: "aws_access_key_id",
    pattern: /\b(?:AKIA|ASIA)[0-9A-Z]{16}\b/g,
    replacement: "[REDACTED:aws_access_key_id]",
  },
  {
    kind: "scm_token",
    pattern: /\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})\b/g,
    replacement: "[REDACTED:scm_token]",
  },
  {
    // `token=…`, `password: …`, `api_key = …`. The value must be at least 8
    // characters so that prose ("the token: which one") is left alone.
    kind: "named_secret_assignment",
    pattern: /\b(password|passwd|pwd|secret|token|api[_-]?key|access[_-]?key|client[_-]?secret|private[_-]?key)\b(\s*[:=]\s*)("[^"]{8,}"|'[^']{8,}'|[^\s"',;]{8,})/gi,
    replacement: "$1$2[REDACTED]",
  },
];

/**
 * Replace known credential shapes in `value`. Idempotent: the marker itself
 * matches no rule, so scrubbing twice is the same as scrubbing once.
 */
export function redactFreeText(value: string): string {
  let redacted = value;
  for (const rule of RULES) redacted = redacted.replace(rule.pattern, rule.replacement);
  return redacted;
}

/** The kinds of material `redactFreeText` would remove from `value`, for tests and audits. */
export function findRedactions(value: string): string[] {
  return RULES.filter((rule) => new RegExp(rule.pattern.source, rule.pattern.flags).test(value)).map((rule) => rule.kind);
}
