import { type RefObject, useEffect, useRef, useState } from "react";

const FALLBACK_WIDTH = 640;

export const useChartWidth = <T extends HTMLElement>(): [RefObject<T | null>, number] => {
	const ref = useRef<T | null>(null);
	const [width, setWidth] = useState<number>(FALLBACK_WIDTH);
	useEffect((): (() => void) => {
		const element = ref.current;
		if (element === null || typeof ResizeObserver === "undefined") {
			return (): void => undefined;
		}
		const observer = new ResizeObserver((entries: ResizeObserverEntry[]): void => {
			const measured = entries[0]?.contentRect.width;
			if (measured !== undefined && measured > 0) {
				setWidth(Math.round(measured));
			}
		});
		observer.observe(element);
		return (): void => observer.disconnect();
	}, []);
	return [ref, width];
};

export const useHover = (): [number | null, (index: number | null) => void] => {
	const [index, setIndex] = useState<number | null>(null);
	return [index, setIndex];
};
