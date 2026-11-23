import { createHash } from "node:crypto";
import { readdirSync, readFileSync, statSync } from "node:fs";
import path from "node:path";
import { pathToFileURL } from "node:url";
import type { ObservationArtifact } from "./observation-capture.js";

/**
 * The observer a GAOT bot uses to capture a run directory.
 *
 * Bots produce work in a run directory — logs, transcripts, screenshots,
 * patches. This module turns "what is in that directory right now" into an
 * observation payload of the same shape the HTTP surface returns, so a bot's
 * local capture and a remote observation are the same object downstream.
 *
 * Its one invariant: **it never invents an artefact it cannot read.** Every
 * entry in `artifacts` corresponds to a file that was opened and hashed; every
 * file that could not be read is named in `unreadable` and left out. There is no
 * placeholder, no synthesised screenshot reference and no default content hash.
 *
 * A run directory that does not exist is an error (`RunObservationError`), not
 * an empty observation: silence is not an observation here either.
 */

export interface RunObservationArtifact extends ObservationArtifact {
  /** Size in bytes, as read. Present because it was measured, never estimated. */
  bytes: number;
}

export interface RunObservation {
  capturedAt: string;
  /** Stable, non-secret locator for the capture: a `file:` URL of the run root. */
  url: string;
  title: string;
  /** 200 means the directory was read; anything unreadable throws instead. */
  statusCode: number;
  correlationId?: string;
  artifacts: RunObservationArtifact[];
  /** Files that exist but could not be read. Named so the gap is visible. */
  unreadable: Array<{ path: string; reason: string }>;
}

export class RunObservationError extends Error {
  constructor(readonly code: string, message: string) {
    super(message);
    this.name = "RunObservationError";
  }
}

export interface ObserveRunOptions {
  correlationId?: string;
  /** Injectable clock; defaults to the system clock. */
  now?: () => Date;
  /** Hard cap on artefacts, so a runaway directory does not build an unbounded payload. */
  maxArtifacts?: number;
  /** Subdirectories to skip (defaults to VCS/agent scratch dirs). */
  ignore?: readonly string[];
}

const DEFAULT_IGNORE = [".git", "node_modules", ".cache", "__pycache__"];

/** File kind from the name — a classifier, never a claim about content. */
export function artifactKindFor(fileName: string): string {
  const extension = path.extname(fileName).toLowerCase();
  switch (extension) {
    case ".png":
    case ".jpg":
    case ".jpeg":
    case ".webp":
    case ".gif":
      return "screenshot";
    case ".log":
      return "log";
    case ".json":
      return "json";
    case ".md":
    case ".mdx":
      return "markdown";
    case ".txt":
      return "text";
    case ".html":
    case ".htm":
      return "html";
    case ".diff":
    case ".patch":
      return "patch";
    default:
      return "file";
  }
}

/**
 * Capture the current artefacts of `runDir`.
 *
 * Deterministic order (sorted relative paths) so a bot's payload diffs cleanly
 * between captures.
 */
export function observeRunDirectory(runDir: string, options: ObserveRunOptions = {}): RunObservation {
  const root = path.resolve(runDir);
  let rootStat;
  try {
    rootStat = statSync(root);
  } catch (error) {
    throw new RunObservationError(
      "run_directory_unreadable",
      `cannot read run directory ${root}: ${(error as Error).message}`,
    );
  }
  if (!rootStat.isDirectory()) {
    throw new RunObservationError("run_directory_not_a_directory", `${root} is not a directory`);
  }

  const clock = options.now ?? (() => new Date());
  const ignore = new Set([...DEFAULT_IGNORE, ...(options.ignore ?? [])]);
  const maxArtifacts = options.maxArtifacts ?? 500;
  const artifacts: RunObservationArtifact[] = [];
  const unreadable: Array<{ path: string; reason: string }> = [];

  for (const relativePath of listFiles(root, ignore).sort()) {
    if (artifacts.length + unreadable.length >= maxArtifacts) break;
    const absolutePath = path.join(root, ...relativePath.split("/"));
    let bytes: Buffer;
    try {
      bytes = readFileSync(absolutePath);
    } catch (error) {
      // Named, omitted, never fabricated.
      unreadable.push({ path: relativePath, reason: (error as Error).message });
      continue;
    }
    const stat = statSync(absolutePath);
    artifacts.push({
      kind: artifactKindFor(relativePath),
      uri: `gaot:run-artifact:${relativePath}`,
      contentHash: `sha256:${createHash("sha256").update(bytes).digest("hex")}`,
      bytes: stat.size,
    });
  }

  return {
    capturedAt: clock().toISOString(),
    url: pathToFileURL(root).toString(),
    title: path.basename(root),
    // 200 is "the directory was read": the only claim this module can back.
    statusCode: 200,
    ...(options.correlationId ? { correlationId: options.correlationId } : {}),
    artifacts,
    unreadable,
  };
}

function listFiles(root: string, ignore: ReadonlySet<string>, prefix = ""): string[] {
  const entries = readdirSync(path.join(root, ...(prefix ? prefix.split("/") : [])), { withFileTypes: true });
  const files: string[] = [];
  for (const entry of entries) {
    if (ignore.has(entry.name)) continue;
    const relative = prefix ? `${prefix}/${entry.name}` : entry.name;
    if (entry.isDirectory()) {
      files.push(...listFiles(root, ignore, relative));
      continue;
    }
    if (entry.isFile()) files.push(relative);
    // Symlinks and other node types are skipped: following them can leave the
    // run directory, and a path outside the run is not the run's artefact.
  }
  return files;
}

/**
 * The bot-side payload as an observation *record*. Useful for the local ledger;
 * it is NOT the request body for `POST /observations`, which takes a URL, not an
 * observation.
 */
export function toObservationRecord(observation: RunObservation): {
  capturedAt: string;
  url: string;
  title: string;
  statusCode: number;
  correlationId?: string;
  artifacts: ObservationArtifact[];
} {
  return {
    capturedAt: observation.capturedAt,
    url: observation.url,
    title: observation.title,
    statusCode: observation.statusCode,
    ...(observation.correlationId ? { correlationId: observation.correlationId } : {}),
    artifacts: observation.artifacts.map(({ kind, uri, contentHash }) => ({ kind, uri, contentHash })),
  };
}
