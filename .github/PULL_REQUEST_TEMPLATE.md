## Type

<!-- one: new feat | refactor | fix | chore -->

- [ ] New feature / Refactor / Bug fix / Chore

## Summary

<!-- One short paragraph: what this PR does and why. Keep it concise; this is what appears in reports. -->

## Changelog

<!-- Human-readable, one verb-leading bullet per line. No implementation detail. For reporting. -->

- Added ...
- Refactored ...
- Fixed ...

## Migration / Env

<!-- Schema, env vars, or infra changes required. Write "None" if not applicable. -->

- [ ] Database migration / schema change
  - [ ] It is additive (DuckDB tables are created on start; the warehouse is rebuilt by `npm run demo`)
- [ ] New or renamed env vars (document in `.env.example`)
- [ ] Infra / config change
- [ ] None

Notes: ...

## Breaking Changes / Feature Impact

<!-- Behavior that changes for existing users/callers, or a new capability unlocked. Write "None" if not applicable. -->

- None

## Version

<!-- Every PR bumps the root package.json version: patch for fix/chore/docs, minor for feature/refactor, major for breaking. It is what /health serves on the API and the web. -->

- [ ] Root `package.json` version bumped: `0.0.0` -> `0.0.0`

## Verification

- [ ] `npm run typecheck` passes (mypy and tsc)
- [ ] `npm run lint` passes (Ruff and Biome)
- [ ] `npm run test` passes (pytest and Vitest)
- [ ] `npm run build` passes

## Follow-up

<!-- Anything intentionally out of scope. Write "None" if not applicable. -->
