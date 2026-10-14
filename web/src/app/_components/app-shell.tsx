import { A } from "@mobily/ts-belt";
import type { FC, ReactElement } from "react";
import { NavLink, Outlet } from "react-router-dom";
import { match } from "ts-pattern";
import { DATE_STYLE, formatWib } from "../../lib/format";
import { APP_MESSAGE } from "../../messages/app/message";
import { APP_VERSION } from "../../shared/version";
import { NAV_BADGE, NAV_ITEMS, type TNavBadge, type TNavItem } from "../_constants/nav";
import { type TShellFacts, useShellFacts } from "../_hooks/use-plant";
import styles from "./app-shell.module.css";
import { BrandMark, NavIcon } from "./nav-icon";

const MAIN_ID = "main";

const badgeCount = (badge: TNavBadge, facts: TShellFacts): number =>
	match(badge)
		.with(NAV_BADGE.ALERTS, (): number => facts.alerts)
		.with(NAV_BADGE.SENSORS, (): number => facts.sensors)
		.with(NAV_BADGE.NONE, (): number => 0)
		.exhaustive();

type TLinkState = { isActive: boolean };

const linkClass = (state: TLinkState): string =>
	state.isActive ? `${styles.link ?? ""} ${styles.active ?? ""}` : (styles.link ?? "");

export const AppShell: FC = (): ReactElement => {
	const facts = useShellFacts();
	return (
		<div className={styles.shell}>
			<a className={styles.skip} href={`#${MAIN_ID}`}>
				{APP_MESSAGE.SKIP}
			</a>
			<aside className={styles.sidebar}>
				<div className={styles.brand}>
					<BrandMark />
					<span>{APP_MESSAGE.PRODUCT}</span>
				</div>
				<nav aria-label={APP_MESSAGE.NAV_LABEL}>
					<ul className={styles.nav}>
						{A.map(NAV_ITEMS, (item: TNavItem) => {
							const count = badgeCount(item.badge, facts);
							return (
								<li key={item.path}>
									<NavLink to={item.path} end={item.end} className={linkClass}>
										<NavIcon icon={item.icon} />
										<span className={styles.linkLabel}>{item.label}</span>
										{count > 0 ? <span className={styles.count}>{count}</span> : null}
									</NavLink>
								</li>
							);
						})}
					</ul>
				</nav>
				<p className={styles.version}>
					{APP_MESSAGE.VERSION} {APP_VERSION}
				</p>
			</aside>
			<div className={styles.body}>
				<header className={styles.topbar}>
					<span className={styles.site}>{facts.site ?? APP_MESSAGE.PRODUCT}</span>
					<span className={styles.clock}>
						{facts.asOf
							? `${APP_MESSAGE.AS_OF} ${formatWib(facts.asOf, DATE_STYLE.DAY_TIME)} ${APP_MESSAGE.ZONE}`
							: null}
					</span>
					<span className={styles.synthetic} title={APP_MESSAGE.SYNTHETIC_HINT}>
						{APP_MESSAGE.SYNTHETIC}
					</span>
				</header>
				<main id={MAIN_ID} className={styles.main}>
					<Outlet />
				</main>
			</div>
		</div>
	);
};
