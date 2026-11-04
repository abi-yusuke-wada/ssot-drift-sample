import { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { fetchTasks } from "./api/client";
import type { Task } from "./api/client";
import { summarizeTasks, visibleTasks } from "./domain/tasks";
import type { TaskFilter } from "./domain/tasks";
import "./style.css";

type TaskState =
  | { status: "loading" }
  | { status: "ready"; tasks: Task[] }
  | { status: "error"; message: string };

const filters: { value: TaskFilter; label: string }[] = [
  { value: "all", label: "すべて" },
  { value: "active", label: "未完了" },
  { value: "completed", label: "完了" },
];

function App() {
  const [state, setState] = useState<TaskState>({ status: "loading" });
  const [filter, setFilter] = useState<TaskFilter>("all");

  useEffect(() => {
    const controller = new AbortController();
    fetchTasks(controller.signal)
      .then((tasks) => setState({ status: "ready", tasks }))
      .catch((error: unknown) => {
        if (controller.signal.aborted) return;
        setState({
          status: "error",
          message: error instanceof Error ? error.message : "タスクを取得できませんでした。",
        });
      });
    return () => controller.abort();
  }, []);

  const summary = state.status === "ready" ? summarizeTasks(state.tasks) : null;

  return (
    <main>
      <header className="masthead">
        <a className="brand" href="/" aria-label="Small Steps ホーム">
          <span className="brand-mark" aria-hidden="true">↗</span> Small Steps
        </a>
        <span className="eyebrow">少しずつ、前へ。</span>
      </header>

      <section className="intro" aria-labelledby="page-title">
        <span className="eyebrow">YOUR TASKS</span>
        <h1 id="page-title">小さな約束を、<br />一つずつ。</h1>
        <p>今やることを確かめて、次の一歩を見つけましょう。</p>
      </section>

      <section className="task-panel" aria-label="タスク一覧">
        <div className="panel-header">
          <h2>タスク一覧</h2>
          {summary && <span className="remaining">あと{summary.remaining}件</span>}
        </div>

        {state.status === "loading" && <p className="message" role="status">読み込んでいます…</p>}
        {state.status === "error" && <p className="message error" role="alert">{state.message}</p>}
        {state.status === "ready" && (
          <>
            <div className="filters" aria-label="表示するタスク">
              {filters.map((option) => (
                <button
                  key={option.value}
                  type="button"
                  aria-pressed={filter === option.value}
                  onClick={() => setFilter(option.value)}
                >
                  {option.label}
                </button>
              ))}
            </div>
            <ul className="task-list">
              {visibleTasks(state.tasks, filter).map((task) => (
                <li key={task.id} className={task.completed ? "completed" : ""}>
                  <span className="task-state" aria-label={task.completed ? "完了" : "未完了"}>
                    {task.completed ? "✓" : ""}
                  </span>
                  <span className="task-title">{task.title}</span>
                  <span className="task-id">#{String(task.id).padStart(2, "0")}</span>
                </li>
              ))}
            </ul>
            {visibleTasks(state.tasks, filter).length === 0 && (
              <p className="message">この条件のタスクはありません。</p>
            )}
            <p className="panel-footer">{summary?.completed} / {summary?.total}件完了</p>
          </>
        )}
      </section>
      <footer className="page-footer">今日の一歩が、明日につながる。</footer>
    </main>
  );
}

const root = document.getElementById("root");
if (!root) throw new Error("Root element is missing");
createRoot(root).render(<App />);
