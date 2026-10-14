import { A } from "@mobily/ts-belt";

export type TScale = (value: number) => number;
export type TExtent = [number, number];

export const indices = (count: number): readonly number[] => (count > 0 ? A.range(0, count - 1) : []);

export const linearScale = (domain: TExtent, range: TExtent): TScale => {
	const span = domain[1] - domain[0] || 1;
	return (value: number): number => range[0] + ((value - domain[0]) / span) * (range[1] - range[0]);
};

export const finiteValues = (values: readonly (number | null | undefined)[]): readonly number[] =>
	A.filter(
		values as (number | null | undefined)[],
		(value: number | null | undefined): boolean => typeof value === "number" && Number.isFinite(value),
	) as readonly number[];

export const extent = (values: readonly (number | null | undefined)[], fallback: TExtent): TExtent => {
	const finite = finiteValues(values);
	if (finite.length === 0) {
		return fallback;
	}
	return [Math.min(...finite), Math.max(...finite)];
};

export const padExtent = (range: TExtent, share = 0.08): TExtent => {
	const span = range[1] - range[0] || Math.abs(range[0]) || 1;
	return [range[0] - span * share, range[1] + span * share];
};

const STEPS = [1, 2, 2.5, 5, 10];

export const niceTicks = (range: TExtent, count = 4): readonly number[] => {
	const span = range[1] - range[0];
	if (!(span > 0)) {
		return [range[0]];
	}
	const raw = span / count;
	const magnitude = 10 ** Math.floor(Math.log10(raw));
	const step =
		(A.find(STEPS, (candidate: number): boolean => candidate * magnitude >= raw) ?? 10) * magnitude;
	const first = Math.ceil(range[0] / step) * step;
	const total = Math.floor((range[1] - first) / step) + 1;
	return A.map(indices(total), (index: number): number => Number((first + index * step).toFixed(10)));
};

const HOUR_MS = 3_600_000;
const TIME_STEPS_HOURS = [1, 2, 3, 6, 12, 24, 48, 72, 168];
const WIB_OFFSET_MS = 7 * HOUR_MS;

export const timeTicks = (range: TExtent, count = 6): readonly number[] => {
	const spanHours = (range[1] - range[0]) / HOUR_MS;
	const stepHours = A.find(TIME_STEPS_HOURS, (step: number): boolean => spanHours / step <= count) ?? 168;
	const step = stepHours * HOUR_MS;
	const first = Math.ceil((range[0] + WIB_OFFSET_MS) / step) * step - WIB_OFFSET_MS;
	const total = Math.floor((range[1] - first) / step) + 1;
	return A.map(indices(total), (index: number): number => first + index * step);
};

export const nearestIndex = (values: readonly number[], target: number): number => {
	let best = 0;
	let distance = Number.POSITIVE_INFINITY;
	A.forEachWithIndex(values, (index: number, value: number): void => {
		const gap = Math.abs(value - target);
		if (gap < distance) {
			best = index;
			distance = gap;
		}
	});
	return best;
};
