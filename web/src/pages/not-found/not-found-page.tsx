import type { FC, ReactElement } from "react";
import { Link } from "react-router-dom";
import { Panel } from "../../components/layout";
import { EmptyState } from "../../components/states";
import ui from "../../components/ui.module.css";
import { APP_MESSAGE } from "../../messages/app/message";
import { ROUTE } from "../../shared/paths";

export const NotFoundPage: FC = (): ReactElement => (
	<Panel>
		<EmptyState title={APP_MESSAGE.NOT_FOUND_TITLE} body={APP_MESSAGE.NOT_FOUND_BODY} />
		<p className={ui.state}>
			<Link to={ROUTE.OVERVIEW} className={ui.button}>
				{APP_MESSAGE.NOT_FOUND_ACTION}
			</Link>
		</p>
	</Panel>
);
