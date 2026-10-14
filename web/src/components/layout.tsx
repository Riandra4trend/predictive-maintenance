import type { FC, ReactElement, ReactNode } from "react";
import styles from "./ui.module.css";

type TPanelProps = {
	title?: string;
	subtitle?: string;
	actions?: ReactNode;
	children: ReactNode;
	className?: string;
	labelledBy?: string;
};

export const Panel: FC<TPanelProps> = (props): ReactElement => (
	<section className={`${styles.panel} ${props.className ?? ""}`} aria-label={props.title}>
		{props.title ? (
			<header className={styles.panelHeader}>
				<div>
					<h2 className={styles.panelTitle}>{props.title}</h2>
					{props.subtitle ? <p className={styles.panelSubtitle}>{props.subtitle}</p> : null}
				</div>
				{props.actions}
			</header>
		) : null}
		<div className={styles.panelBody}>{props.children}</div>
	</section>
);

type TPageHeaderProps = { title: string; subtitle?: string; aside?: ReactNode; lead?: ReactNode };

export const PageHeader: FC<TPageHeaderProps> = (props): ReactElement => (
	<header className={styles.pageHeader}>
		<div>
			{props.lead}
			<h1 className={styles.pageTitle}>{props.title}</h1>
			{props.subtitle ? <p className={styles.pageSubtitle}>{props.subtitle}</p> : null}
		</div>
		{props.aside}
	</header>
);

type TKpiTileProps = { label: string; value: string; hint?: string; accent?: ReactNode };

export const KpiTile: FC<TKpiTileProps> = (props): ReactElement => (
	<div className={`${styles.panel} ${styles.kpi}`}>
		<span className={styles.kpiLabel}>{props.label}</span>
		<span className={styles.kpiAccent}>
			{props.accent}
			<span className={styles.kpiValue}>{props.value}</span>
		</span>
		{props.hint ? <span className={styles.kpiHint}>{props.hint}</span> : null}
	</div>
);
