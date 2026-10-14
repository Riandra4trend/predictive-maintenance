import { A } from "@mobily/ts-belt";
import type { FC, ReactElement } from "react";
import styles from "./ui.module.css";

export type TSegmentOption<T extends string | number> = { value: T; label: string };

type TSegmentedProps<T extends string | number> = {
	label: string;
	value: T;
	options: TSegmentOption<T>[];
	onChange: (value: T) => void;
};

export const Segmented = <T extends string | number>(props: TSegmentedProps<T>): ReactElement => (
	<fieldset className={styles.segmented} aria-label={props.label}>
		{A.map(props.options, (option: TSegmentOption<T>) => (
			<button
				key={String(option.value)}
				type="button"
				className={styles.segment}
				aria-pressed={option.value === props.value}
				onClick={(): void => props.onChange(option.value)}
			>
				{option.label}
			</button>
		))}
	</fieldset>
);

type TLegendItem = { key: string; label: string; swatch: string; line?: boolean };

type TLegendProps = { items: TLegendItem[] };

export const Legend: FC<TLegendProps> = (props): ReactElement => (
	<div className={styles.legend}>
		{A.map(props.items, (item: TLegendItem) => (
			<span key={item.key} className={styles.legendItem}>
				{item.line ? (
					<span className={styles.swatchLine} style={{ borderTopColor: item.swatch }} />
				) : (
					<span className={styles.swatch} style={{ background: item.swatch }} />
				)}
				{item.label}
			</span>
		))}
	</div>
);
