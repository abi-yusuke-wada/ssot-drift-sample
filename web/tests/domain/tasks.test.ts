import { describe, expect, it } from "vitest";
import { summarizeTasks, visibleTasks } from "../../src/domain/tasks";
import type { Task } from "../../src/api/client";

const tasks: Task[] = [
  { id: 1, title: "小さな契約を決める", completed: true },
  { id: 2, title: "変更を検証する", completed: false },
  { id: 3, title: "結果を共有する", completed: false },
];

describe("summarizeTasks", () => {
  it("counts completed and remaining tasks separately", () => {
    expect(summarizeTasks(tasks)).toEqual({ total: 3, completed: 1, remaining: 2 });
  });

  it("handles an empty list", () => {
    expect(summarizeTasks([])).toEqual({ total: 0, completed: 0, remaining: 0 });
  });

  it("handles a list with no remaining tasks", () => {
    expect(summarizeTasks([tasks[0]])).toEqual({ total: 1, completed: 1, remaining: 0 });
  });
});

describe("visibleTasks", () => {
  it("selects only active tasks while preserving their order", () => {
    expect(visibleTasks(tasks, "active")).toEqual([tasks[1], tasks[2]]);
  });

  it("selects only completed tasks", () => {
    expect(visibleTasks(tasks, "completed")).toEqual([tasks[0]]);
  });

  it("returns an independent array for the all filter", () => {
    const visible = visibleTasks(tasks, "all");
    expect(visible).toEqual(tasks);
    expect(visible).not.toBe(tasks);
    visible.pop();
    expect(tasks).toHaveLength(3);
  });

  it("returns an empty list when no tasks match", () => {
    expect(visibleTasks([tasks[0]], "active")).toEqual([]);
    expect(visibleTasks([tasks[1]], "completed")).toEqual([]);
  });
});
