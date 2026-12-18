// Every /api/v1 route, in one list: the registry mounts it and the contract-coverage test reads it.
import { Router } from "express";
import { registerRoutes, type AnyRoute, type RegistryDeps } from "../registry.ts";
import { meRoutes, type MeDeps } from "./me.ts";

export type V1Services = MeDeps;

export const v1Routes = (services: V1Services): AnyRoute[] => [...meRoutes(services)];

export const v1Router = (services: V1Services, deps: RegistryDeps): Router =>
  registerRoutes(Router(), v1Routes(services), deps);
