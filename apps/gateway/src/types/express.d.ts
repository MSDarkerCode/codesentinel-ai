// Fields the Gateway middleware adds to Express requests and responses.
import type { Logger } from "../lib/logger.ts";
import type { ErrorCode } from "../lib/errors.ts";

declare global {
  // Express exposes its request and locals types for augmentation through this namespace.
  namespace Express {
    interface Request {
      /** Request ID from X-Request-Id or generated (FR-SYS-03). */
      id: string;
      /** Logger bound to the request ID. */
      log: Logger;
      /** Set by requireUser from the verified JWT; T-GW-002's ctxFrom copies it into Ctx. */
      user?: { id: string; role: "user" | "admin" };
    }
    interface Locals {
      /** Mount prefix recorded by markMount (for the logged route template). */
      mountPath?: string;
      /** Set by the error handler; read by the request logger. */
      failure?: { code: ErrorCode; err?: { type: string; stack?: string } };
    }
  }
}
