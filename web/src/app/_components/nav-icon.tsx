import type { FC, ReactElement } from "react";
import { match } from "ts-pattern";
import { NAV_ICON, type TNavIcon } from "../_constants/nav";

type TNavIconProps = { icon: TNavIcon };

export const NavIcon: FC<TNavIconProps> = (props): ReactElement => (
	<svg
		width={18}
		height={18}
		viewBox="0 0 20 20"
		fill="none"
		stroke="currentColor"
		strokeWidth={1.6}
		strokeLinecap="round"
		strokeLinejoin="round"
		aria-hidden="true"
	>
		{match(props.icon)
			.with(
				NAV_ICON.GRID,
				(): ReactElement => <path d="M3 3h6v6H3zM11 3h6v6h-6zM3 11h6v6H3zM11 11h6v6h-6z" />,
			)
			.with(NAV_ICON.INBOX, (): ReactElement => <path d="M3 11h4l1.5 2.5h3L13 11h4M4.5 4h11L17 11v5H3v-5z" />)
			.with(
				NAV_ICON.SENSOR,
				(): ReactElement => (
					<path d="M10 11.5a1.5 1.5 0 1 0 0-3 1.5 1.5 0 0 0 0 3zM6.5 13.5a5 5 0 0 1 0-7M13.5 6.5a5 5 0 0 1 0 7M4 16a8.5 8.5 0 0 1 0-12M16 4a8.5 8.5 0 0 1 0 12" />
				),
			)
			.with(NAV_ICON.LIFE, (): ReactElement => <path d="M3 15 8 9l3 3 6-8M13 4h4v4" />)
			.with(NAV_ICON.REPORT, (): ReactElement => <path d="M5 3h7l3 3v11H5zM8 13V10M10.5 13V8M13 13v-2" />)
			.exhaustive()}
	</svg>
);

export const BrandMark: FC = (): ReactElement => (
	<svg width={22} height={22} viewBox="0 0 32 32" aria-hidden="true">
		<rect x="1" y="1" width="30" height="30" rx="7" fill="none" stroke="currentColor" strokeWidth="2" />
		<path
			d="M6 18h4.5l2.4-6.5 3.8 11 2.8-8.2 1.9 3.7H26"
			fill="none"
			stroke="currentColor"
			strokeWidth="2.4"
			strokeLinecap="round"
			strokeLinejoin="round"
		/>
	</svg>
);
