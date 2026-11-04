import type { components } from "./generated";
import { isErrorCode } from "./errorCodes";

export type Task = components["schemas"]["Task"];

export async function fetchTasks(signal?: AbortSignal): Promise<Task[]> {
  const response = await fetch("/api/tasks", { signal });
  if (!response.ok) {
    const error: Partial<components["schemas"]["ApiError"]> = await response
      .json()
      .catch(() => ({}));
    if (isErrorCode(error.code)) {
      throw new Error(`${error.message ?? "タスクを取得できませんでした"} (${error.code})`);
    }
    throw new Error("タスクを取得できませんでした。時間をおいて再読み込みしてください。");
  }
  return response.json();
}
