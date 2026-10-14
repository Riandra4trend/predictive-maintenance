import type { UseMutationResult } from "@tanstack/react-query";
import { useState } from "react";
import {
	ALERT_KIND,
	MACHINE_VERDICTS,
	SENSOR_VERDICTS,
	type TAlertKind,
	type TVerdict,
	VERDICT,
} from "../../../shared/domain";
import type { TAlert, TResolveInput } from "../../../shared/types/alerts";

export type TResolveForm = {
	by: string;
	verdict: TVerdict;
	finding: string;
	note: string;
	verdicts: TVerdict[];
	valid: boolean;
	setBy: (value: string) => void;
	setVerdict: (value: TVerdict) => void;
	setFinding: (value: string) => void;
	setNote: (value: string) => void;
	submit: () => void;
};

const MIN_NAME = 2;

export const verdictsFor = (kind: TAlertKind): TVerdict[] =>
	kind === ALERT_KIND.MACHINE ? MACHINE_VERDICTS : SENSOR_VERDICTS;

const blankToNull = (value: string): string | null => (value.trim() === "" ? null : value.trim());

export const useResolveForm = (
	alert: TAlert,
	resolve: UseMutationResult<TAlert, Error, TResolveInput>,
): TResolveForm => {
	const verdicts = verdictsFor(alert.kind);
	const [by, setBy] = useState<string>("");
	const [verdict, setVerdict] = useState<TVerdict>(verdicts[0] ?? VERDICT.CONFIRMED_FAULT);
	const [finding, setFinding] = useState<string>("");
	const [note, setNote] = useState<string>("");
	const valid = by.trim().length >= MIN_NAME;
	return {
		by,
		verdict,
		finding,
		note,
		verdicts,
		valid,
		setBy,
		setVerdict,
		setFinding,
		setNote,
		submit: (): void => {
			if (valid) {
				resolve.mutate({ by: by.trim(), verdict, finding: blankToNull(finding), note: blankToNull(note) });
			}
		},
	};
};
