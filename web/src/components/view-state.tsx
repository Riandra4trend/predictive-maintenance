import type { ReactElement } from "react";
import { match } from "ts-pattern";
import { type TView, VIEW } from "../lib/view";
import { Panel } from "./layout";
import { ErrorState, LoadingBlock } from "./states";

type TViewStateProps<T> = {
	view: TView<T>;
	label: string;
	lines?: number;
	children: (data: T) => ReactElement;
};

export const ViewState = <T,>(props: TViewStateProps<T>): ReactElement =>
	match(props.view)
		.with(
			{ kind: VIEW.LOADING },
			(): ReactElement => (
				<Panel>
					<LoadingBlock lines={props.lines ?? 6} label={props.label} />
				</Panel>
			),
		)
		.with(
			{ kind: VIEW.ERROR },
			(state): ReactElement => (
				<Panel>
					<ErrorState error={state.error} onRetry={state.retry} />
				</Panel>
			),
		)
		.with({ kind: VIEW.READY }, (state): ReactElement => props.children(state.data))
		.exhaustive();
