export const ERROR_CODES = [
  "TASK_NOT_FOUND",
  "INVALID_TASK_ID",
] as const;

export type ErrorCode = (typeof ERROR_CODES)[number];

export function isErrorCode(value: unknown): value is ErrorCode {
  return typeof value === "string" && ERROR_CODES.some((code) => code === value);
}
