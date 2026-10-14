import { A } from "@mobily/ts-belt";

const COMMAND = { MOVE: "M", LINE: "L", CLOSE: "Z" } as const;

type TPoint = { x: number; y: number };

const runs = (xs: readonly number[], ys: readonly (number | null)[]): TPoint[][] =>
	A.reduceWithIndex(
		xs as number[],
		[[]] as TPoint[][],
		(acc: TPoint[][], x: number, index: number): TPoint[][] => {
			const y = ys[index];
			const current = acc[acc.length - 1] as TPoint[];
			if (y === null || y === undefined || !Number.isFinite(y)) {
				if (current.length > 0) {
					acc.push([]);
				}
				return acc;
			}
			current.push({ x, y });
			return acc;
		},
	);

const round = (value: number): string => value.toFixed(1);

export const linePath = (xs: readonly number[], ys: readonly (number | null)[]): string =>
	A.join(
		A.map(
			A.filter(runs(xs, ys), (run: TPoint[]): boolean => run.length > 0),
			(run: TPoint[]): string =>
				A.join(
					A.mapWithIndex(
						run,
						(index: number, point: TPoint): string =>
							`${index === 0 ? COMMAND.MOVE : COMMAND.LINE}${round(point.x)} ${round(point.y)}`,
					),
					"",
				),
		),
		"",
	);

export const areaPath = (
	xs: readonly number[],
	lows: readonly (number | null)[],
	highs: readonly (number | null)[],
): string => {
	const lowRuns = runs(xs, lows);
	const highRuns = runs(xs, highs);
	return A.join(
		A.mapWithIndex(lowRuns, (index: number, low: TPoint[]): string => {
			const high = highRuns[index] ?? [];
			if (low.length < 2 || high.length !== low.length) {
				return "";
			}
			const top = A.mapWithIndex(
				high,
				(position: number, point: TPoint): string =>
					`${position === 0 ? COMMAND.MOVE : COMMAND.LINE}${round(point.x)} ${round(point.y)}`,
			);
			const bottom = A.map(
				A.reverse(low),
				(point: TPoint): string => `${COMMAND.LINE}${round(point.x)} ${round(point.y)}`,
			);
			return `${A.join(top, "")}${A.join(bottom, "")}${COMMAND.CLOSE}`;
		}),
		"",
	);
};
