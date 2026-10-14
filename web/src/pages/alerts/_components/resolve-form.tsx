import { A } from "@mobily/ts-belt";
import type { UseMutationResult } from "@tanstack/react-query";
import type { FC, FormEvent, ReactElement } from "react";
import ui from "../../../components/ui.module.css";
import { errorText } from "../../../lib/api-client";
import { ALERTS_MESSAGE } from "../../../messages/alerts/message";
import { VERDICT_LABEL } from "../../../messages/domain/message";
import type { TVerdict } from "../../../shared/domain";
import type { TAlert, TResolveInput } from "../../../shared/types/alerts";
import { useResolveForm } from "../_hooks/use-resolve-form";
import styles from "./alerts.module.css";

type TResolveFormProps = { alert: TAlert; resolve: UseMutationResult<TAlert, Error, TResolveInput> };

const FIELD = {
	BY: "resolve-by",
	VERDICT: "resolve-verdict",
	FINDING: "resolve-finding",
	NOTE: "resolve-note",
} as const;

export const ResolveForm: FC<TResolveFormProps> = (props): ReactElement => {
	const form = useResolveForm(props.alert, props.resolve);
	const onSubmit = (event: FormEvent<HTMLFormElement>): void => {
		event.preventDefault();
		form.submit();
	};
	return (
		<form className={styles.form} onSubmit={onSubmit}>
			<h3 className={styles.formTitle}>{ALERTS_MESSAGE.RESOLVE_TITLE}</h3>
			<label htmlFor={FIELD.BY}>{ALERTS_MESSAGE.TECHNICIAN}</label>
			<input
				id={FIELD.BY}
				value={form.by}
				placeholder={ALERTS_MESSAGE.TECHNICIAN_HINT}
				autoComplete="off"
				onChange={(event): void => form.setBy(event.target.value)}
			/>
			<label htmlFor={FIELD.VERDICT}>{ALERTS_MESSAGE.VERDICT}</label>
			<select
				id={FIELD.VERDICT}
				value={form.verdict}
				onChange={(event): void => form.setVerdict(event.target.value as TVerdict)}
			>
				{A.map(form.verdicts, (verdict: TVerdict) => (
					<option key={verdict} value={verdict}>
						{VERDICT_LABEL[verdict]}
					</option>
				))}
			</select>
			<label htmlFor={FIELD.FINDING}>{ALERTS_MESSAGE.FINDING}</label>
			<input
				id={FIELD.FINDING}
				value={form.finding}
				placeholder={ALERTS_MESSAGE.FINDING_HINT}
				onChange={(event): void => form.setFinding(event.target.value)}
			/>
			<label htmlFor={FIELD.NOTE}>{ALERTS_MESSAGE.NOTE}</label>
			<textarea
				id={FIELD.NOTE}
				rows={2}
				value={form.note}
				onChange={(event): void => form.setNote(event.target.value)}
			/>
			{props.resolve.isError ? <p className={styles.formError}>{errorText(props.resolve.error)}</p> : null}
			<button
				type="submit"
				className={`${ui.button} ${ui.primary}`}
				disabled={!form.valid || props.resolve.isPending}
			>
				{props.resolve.isPending ? ALERTS_MESSAGE.SAVING : ALERTS_MESSAGE.RESOLVE}
			</button>
		</form>
	);
};
