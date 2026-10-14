import { A } from "@mobily/ts-belt";
import { SENSOR_STATUS, type TSensorStatus } from "../shared/domain";

export type TSegment<T> = { from: number; to: number; value: T };

export const segments = <T>(starts: readonly number[], values: readonly T[], width: number): TSegment<T>[] =>
	A.reduceWithIndex(
		starts as number[],
		[] as TSegment<T>[],
		(acc: TSegment<T>[], start: number, index: number): TSegment<T>[] => {
			const value = values[index] as T;
			const last = acc[acc.length - 1];
			if (last !== undefined && last.value === value && Math.abs(last.to - start) < 1) {
				last.to = start + width;
				return acc;
			}
			acc.push({ from: start, to: start + width, value });
			return acc;
		},
	);

const ISSUES: TSensorStatus[] = [
	SENSOR_STATUS.SPIKES,
	SENSOR_STATUS.STUCK,
	SENSOR_STATUS.FLATLINE,
	SENSOR_STATUS.DRIFT,
];

export const isSensorIssue = (status: TSensorStatus): boolean => A.includes(ISSUES, status);

export const issueSegments = (
	starts: readonly number[],
	statuses: readonly TSensorStatus[],
	width: number,
): readonly TSegment<TSensorStatus>[] =>
	A.filter(segments(starts, statuses, width), (segment: TSegment<TSensorStatus>): boolean =>
		isSensorIssue(segment.value),
	);

export const clampIndex = (value: number | null, ceiling: number): number | null =>
	value === null ? null : Math.min(Math.max(value, 0), ceiling);

export const windowWidthMs = (minutes: number): number => minutes * 60_000;
