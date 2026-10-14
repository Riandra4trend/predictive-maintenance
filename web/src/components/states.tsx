import { A } from "@mobily/ts-belt";
import type { FC, ReactElement } from "react";
import { errorReference, errorText } from "../lib/api-client";
import { SHAPE } from "../lib/tone";
import { APP_MESSAGE } from "../messages/app/message";
import { ERROR_MESSAGE } from "../messages/errors/message";
import { StateIcon } from "./state-icon";
import styles from "./ui.module.css";

type TLoadingProps = { lines?: number; label: string };

export const LoadingBlock: FC<TLoadingProps> = (props): ReactElement => (
	<div className={styles.skeleton} role="status" aria-live="polite" aria-label={props.label}>
		{A.map(A.range(1, props.lines ?? 4), (line: number) => (
			<span key={line} className={styles.skeletonLine} style={{ width: `${100 - (line % 3) * 18}%` }} />
		))}
	</div>
);

type TEmptyProps = { title: string; body: string };

export const EmptyState: FC<TEmptyProps> = (props): ReactElement => (
	<div className={styles.state}>
		<StateIcon shape={SHAPE.RING} size={22} />
		<p className={styles.stateTitle}>{props.title}</p>
		<p>{props.body}</p>
	</div>
);

type TErrorProps = { error: unknown; onRetry?: () => void };

export const ErrorState: FC<TErrorProps> = (props): ReactElement => {
	const reference = errorReference(props.error);
	return (
		<div className={styles.state} role="alert">
			<StateIcon shape={SHAPE.TRIANGLE} size={22} />
			<p className={styles.stateTitle}>{ERROR_MESSAGE.TITLE}</p>
			<p>{errorText(props.error)}</p>
			{reference ? (
				<p className={styles.reference}>
					{ERROR_MESSAGE.REFERENCE} {reference}
				</p>
			) : null}
			{props.onRetry ? (
				<button type="button" className={styles.button} onClick={props.onRetry}>
					{APP_MESSAGE.RETRY}
				</button>
			) : null}
		</div>
	);
};
