# TypeScript conventions

These rules come from the shared engineering standard, adapted to this dashboard (React 19, Vite, react-router, TanStack Query, Vitest, Biome). They apply to every `.ts` and `.tsx` file in `web/`, scripts included. Read the whole file before writing code and again before calling the work done; the rule most often missed on the second pass is **no plain strings**.

## Component signature

```tsx
export const OverviewPage: FC = (): ReactElement => { ... };

export const AssetTileCard: FC<TAssetTileProps> = (props): ReactElement => (
	<Link to={assetRoute(props.tile.asset_id)}>...</Link>
);
```

- The const carries `FC`, or `FC<TProps>` when the component takes props, and the return type `ReactElement` is written out
- Props are never destructured in the parameter list; they are read as `props.x`
- `FC` cannot carry a type parameter, so the two generic components (`Segmented<T>`, `ViewState<T>`) are typed arrow functions with the same shape: `(props: TProps<T>): ReactElement =>`
- A page keeps its private pieces beside it in `_components/` and `_hooks/`

## Arrow functions only

Every function is an arrow function assigned to a `const`: components, hooks, helpers and scripts. The `function` keyword is not used.

## No plain strings

- **User-facing copy** (labels, status text, error messages, empty states, button text) lives in `web/src/messages/<feature>/message.ts` as `SCREAMING_SNAKE` objects declared `as const`. Components and hooks import the constant; they never contain the sentence
- **Domain keys and enum-like values** (asset states, severities, sensor statuses, signals, regimes, verdicts, routes, API paths, query keys, search parameters) live in `web/src/shared/` as `as const` objects with the union type derived from them, and every call site references the constant, `match(...).with(...)` arms included
- **Exempt**: CSS module class names and SVG attribute syntax
- A placeholder for an empty value is `FORMAT_MESSAGE.DASH` (`"-"`)

## Page state

A page hook wraps each query with `toView` (`web/src/lib/view.ts`), which returns `{ kind: READY, data }`, `{ kind: ERROR, error, retry }` or `{ kind: LOADING }` by matching the query status with ts-pattern. `ViewState` renders loading, error and ready states the same way on every page, so the ready branch receives data that is already narrowed and no `if` chain decides what to show.

## File size

200 lines at most per file, stylesheets included. Split by responsibility (one component, one hook, one module per concern), not by chopping a file in half.

## Logic apart from UI

Components render and nothing else. Data fetching, mutations, URL state, derived state and business logic live in a hook (`_hooks/use-*.ts`) or a plain module (`web/src/lib/`), never inline in JSX.

## No comments

Code has to read clearly enough that a comment adds nothing: rename, extract or restructure instead. A genuine external constraint belongs in the pull request description or the docs.

## Naming

- `T` for every `type` alias, object shapes included: `TAssetTileProps`, `TPlantOverview`
- `I` only for a literal `interface`, which this app does not need
- `E` for enums and error classes: `EApiError`

No inline object types on parameters: an input shape is a named type, and API shapes come from `web/src/shared/types/`, which mirror the API responses.

## Conditionals and collections

- `ts-pattern` replaces `if`/`else` chains, `switch` and nested ternaries; use `.exhaustive()` unless a fallback is intentional. A plain ternary for one true/false branch and a single guard `if` are fine
- `@mobily/ts-belt` (`A`, `D`, `G`) replaces native array and object methods. Its arrays are read-only, so types that receive them say `readonly T[]`. Native syntax is fine where ts-belt has no equivalent: literals, spread, destructuring. A Node script loads ts-belt through `createRequire`, because its ES build uses directory imports that Node cannot resolve

## Explicit return types

Every function, arrow function and method declares its return type, tests included (`(): void =>` for `describe` and `it` callbacks).

## Logging and errors

- Log through `web/src/lib/logger.ts` with an event name from `LOG_EVENT` and fields, never `console` directly. Lines are JSON with the service and the version; values under sensitive keys (technician names and notes included), e-mail addresses, phone numbers and bearer tokens are masked
- API failures are `EApiError` values with a stable `code` and the server's `request_id`. Show the copy for the code from `ERROR_MESSAGE` and the request id as the reference. Never show an exception message verbatim

## Formatting and lint

Biome formats and lints everything under `web/src`, `web/scripts` and `web/vite.config.ts` (tabs, double quotes, line width 110). `npm run lint:web` runs it and `npm run typecheck` runs the strict `tsc` checks for the app and the Node tooling.

## No em dashes

The em dash (U+2014) and the en dash (U+2013) are not used anywhere: not in code, copy, comments, tests or fixtures, and no lookalike glyph stands in for them.
