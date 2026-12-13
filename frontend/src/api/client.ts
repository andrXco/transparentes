// Typed fetch client generated from docs/arquitectura/openapi.yaml (`pnpm gen:api`).
// It only moves data: business rules, identity, cryptography and privacy stay in the backend.
import type { components, paths } from "./schema";
import { readCredential, type CredentialKind } from "./session";

export type Schemas = components["schemas"];
export type ApiErrorCode = Schemas["Error"]["error"]["code"];
export type ClientErrorCode = "network_error" | "unexpected_response" | "missing_credential";

export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly code: ApiErrorCode | ClientErrorCode,
  ) {
    super(`API ${status || "sin respuesta"}: ${code}`);
    this.name = "ApiError";
  }
}

type Method = "get" | "post";
type Operation<P extends keyof paths, M extends Method> = NonNullable<paths[P][M]>;
export type PathsWith<M extends Method> = {
  [P in keyof paths]: [NonNullable<paths[P][M]>] extends [never] ? never : P;
}[keyof paths];

type Parameters<O> = O extends { parameters: infer Found } ? Found : never;
type PathParameters<O> = Parameters<O> extends { path: infer Found } ? Found : never;
type QueryParameters<O> = Parameters<O> extends { query?: infer Found } ? Found : never;
// Operations without a body declare `requestBody?: never`, which must not make `body` required.
type RequestBody<O> = O extends { requestBody?: infer Found } ? NonNullable<Found> : never;
type JsonBody<O> = [RequestBody<O>] extends [never]
  ? never
  : RequestBody<O> extends { content: { "application/json": infer Found } }
    ? O extends { requestBody: unknown }
      ? Found
      : Found | undefined
    : never;
type SuccessStatus = 200 | 201 | 202 | 204;
export type Success<O> = O extends { responses: infer Responses }
  ? {
      [Status in keyof Responses]: Status extends SuccessStatus
        ? Responses[Status] extends { content: { "application/json": infer Found } }
          ? Found
          : undefined
        : never;
    }[keyof Responses]
  : never;

type Options<O> = ([PathParameters<O>] extends [never] ? { path?: never } : { path: PathParameters<O> }) &
  ([QueryParameters<O>] extends [never] ? { query?: never } : { query?: QueryParameters<O> }) &
  ([JsonBody<O>] extends [never] ? { body?: never } : { body: JsonBody<O> }) & {
    auth?: CredentialKind;
    signal?: AbortSignal;
  };

const ERROR_CODES: readonly ApiErrorCode[] = [
  "unauthenticated", "forbidden", "not_found", "invalid_request", "invalid_transition",
  "duplicate_review_required", "origin_conflict", "already_registered", "unavailable",
];

function buildUrl(template: string, path?: object, query?: object): string {
  const route = template.replace(/\{([^}]+)\}/g, (_, name: string) => {
    const value = (path as Record<string, unknown> | undefined)?.[name];
    if (value === undefined || value === null) throw new ApiError(0, "unexpected_response");
    return encodeURIComponent(String(value));
  });
  const search = new URLSearchParams();
  for (const [name, value] of Object.entries(query ?? {})) {
    if (value !== undefined && value !== null && value !== "") search.set(name, String(value));
  }
  const suffix = search.toString();
  return suffix ? `${route}?${suffix}` : route;
}

async function request<M extends Method, P extends PathsWith<M>>(
  method: M,
  template: P,
  options: Options<Operation<P, M>>,
): Promise<Success<Operation<P, M>>> {
  const { path, query, body, auth, signal } = options as {
    path?: object; query?: object; body?: unknown; auth?: CredentialKind; signal?: AbortSignal;
  };
  const headers: Record<string, string> = { Accept: "application/json" };
  if (body !== undefined) headers["Content-Type"] = "application/json";
  if (auth) {
    const credential = readCredential(auth);
    if (!credential) throw new ApiError(401, "missing_credential");
    headers.Authorization = `Bearer ${credential}`;
  }

  let response: Response;
  try {
    response = await fetch(buildUrl(template, path, query), {
      method: method.toUpperCase(),
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
      credentials: "same-origin",
      signal,
    });
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") throw error;
    throw new ApiError(0, "network_error");
  }

  if (response.status === 204) return undefined as Success<Operation<P, M>>;
  const payload: unknown = await response.json().catch(() => undefined);
  if (!response.ok) {
    const code = (payload as { error?: { code?: unknown } } | undefined)?.error?.code;
    throw new ApiError(
      response.status,
      ERROR_CODES.includes(code as ApiErrorCode) ? (code as ApiErrorCode) : "unexpected_response",
    );
  }
  if (payload === undefined) throw new ApiError(response.status, "unexpected_response");
  return payload as Success<Operation<P, M>>;
}

export const api = {
  get: <P extends PathsWith<"get">>(template: P, options: Options<Operation<P, "get">>) =>
    request("get", template, options),
  post: <P extends PathsWith<"post">>(template: P, options: Options<Operation<P, "post">>) =>
    request("post", template, options),
};
