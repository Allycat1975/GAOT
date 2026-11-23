#!/usr/bin/env node
/**
 * CLI for the run observer.
 *
 *   tsx server/src/mycelium/run-observer-cli.ts --run <dir> [--correlation <id>] [--pretty]
 *
 * Prints the observation payload for the run directory as JSON on stdout. Exits
 * non-zero (and prints nothing on stdout) when the directory cannot be read, so
 * a bot that pipes this into a recorder never records an empty observation.
 */
import { observeRunDirectory, RunObservationError, toObservationRecord } from "./run-observer.js";

interface Args {
  run: string | null;
  correlationId: string | null;
  pretty: boolean;
  record: boolean;
}

function parseArgs(argv: string[]): Args {
  const args: Args = { run: null, correlationId: null, pretty: false, record: false };
  for (let index = 0; index < argv.length; index += 1) {
    const arg = argv[index];
    switch (arg) {
      case "--run":
        args.run = argv[++index] ?? null;
        break;
      case "--correlation":
      case "--correlation-id":
        args.correlationId = argv[++index] ?? null;
        break;
      case "--pretty":
        args.pretty = true;
        break;
      case "--record":
        // Payload trimmed to the record shape the observation table stores.
        args.record = true;
        break;
      case "--help":
      case "-h":
        process.stdout.write(
          "usage: run-observer --run <dir> [--correlation <id>] [--record] [--pretty]\n",
        );
        process.exit(0);
        break;
      default:
        if (!arg.startsWith("--") && args.run === null) {
          args.run = arg;
          break;
        }
        process.stderr.write(`unknown argument: ${arg}\n`);
        process.exit(2);
    }
  }
  return args;
}

const args = parseArgs(process.argv.slice(2));
if (!args.run) {
  process.stderr.write("run-observer: --run <dir> is required\n");
  process.exit(2);
}

try {
  const observation = observeRunDirectory(args.run, {
    ...(args.correlationId ? { correlationId: args.correlationId } : {}),
  });
  const payload = args.record ? toObservationRecord(observation) : observation;
  process.stdout.write(`${JSON.stringify(payload, null, args.pretty ? 2 : 0)}\n`);
} catch (error) {
  if (error instanceof RunObservationError) {
    process.stderr.write(`run-observer: ${error.code}: ${error.message}\n`);
    process.exit(1);
  }
  throw error;
}
