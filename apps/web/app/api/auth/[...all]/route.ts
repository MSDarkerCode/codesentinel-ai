// Better Auth HTTP handler (/api/auth/*). The instance is created on the first request.
import { toNextJsHandler } from "better-auth/next-js";
import { getAuth } from "@/lib/auth";

export const dynamic = "force-dynamic";

export const { GET, POST } = toNextJsHandler((request) => getAuth().handler(request));
