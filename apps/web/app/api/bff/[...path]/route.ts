// BFF proxy (/api/bff/*): the only way the browser reaches the Gateway. Owned by DA-FE; DA-BE and DA-SEC review.
import { getBffHandler } from "@/lib/bff/server";

export const dynamic = "force-dynamic";

const handle = (request: Request): Promise<Response> => getBffHandler()(request);

export { handle as GET, handle as POST, handle as PUT, handle as PATCH, handle as DELETE };
