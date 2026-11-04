import type { Task } from "../api/client";

export type TaskFilter = "all" | "active" | "completed";

export function summarizeTasks(tasks: readonly Task[]) {
  const completed = tasks.filter((task) => task.completed).length;
  return {
    total: tasks.length,
    completed,
    remaining: tasks.length - completed,
  };
}

export function visibleTasks(tasks: readonly Task[], filter: TaskFilter): Task[] {
  if (filter === "active") {
    return tasks.filter((task) => !task.completed);
  }
  if (filter === "completed") {
    return tasks.filter((task) => task.completed);
  }
  return [...tasks];
}
