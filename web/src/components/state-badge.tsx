import type { FC, ReactElement } from "react";
import { stateShape, stateTone } from "../lib/tone";
import { STATE_LABEL } from "../messages/domain/message";
import type { TAssetState } from "../shared/domain";
import { StateIcon } from "./state-icon";
import styles from "./ui.module.css";

type TStateBadgeProps = { state: TAssetState; label?: string };

export const StateBadge: FC<TStateBadgeProps> = (props): ReactElement => (
	<span className={`${styles.badge} ${styles[stateTone(props.state)]}`}>
		<StateIcon shape={stateShape(props.state)} size={13} />
		{props.label ?? STATE_LABEL[props.state]}
	</span>
);
