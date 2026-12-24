import { spawn } from "node:child_process";
const PGBIN = "C:/Users/Laurien/Downloads/genesis_holdings/GAOT/node_modules/.pnpm/@embedded-postgres+windows-x64@18.1.0-beta.16/node_modules/@embedded-postgres/windows-x64/native/bin";
const DATA = "C:/Users/Laurien/Downloads/genesis_holdings/GAOT/.local-state/gaot-home/instances/default/db";
const LOG = "C:/Users/Laurien/AppData/Local/hermes/cache/scratch/pg2.log";
const child = spawn(`${PGBIN}/pg_ctl.exe`, ["-D", DATA, "-o", "-p 54329", "-l", LOG, "start"], {
  detached: true, stdio: "ignore", windowsHide: true,
});
child.unref();
console.log("spawned pg_ctl", child.pid);
