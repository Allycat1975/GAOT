# MYCI contract consumer migration

GAOT's current workspace package is a temporary compatibility copy. MYCI owns
the canonical, publishable `@genesisholdings/mycelium-contracts` package.

The release gate is run in MYCI with:

```text
pnpm --filter @genesisholdings/mycelium-contracts run verify:gaot-compatibility
```

After an approved registry publication of the validated MYCI version, replace
GAOT server's `workspace:*` dependency with that exact published version,
refresh its lockfile, and remove `packages/mycelium-contracts`. Until then the
workspace copy remains intentionally in place so the GAOT harness stays
installable and testable; it must not receive independent feature changes.
