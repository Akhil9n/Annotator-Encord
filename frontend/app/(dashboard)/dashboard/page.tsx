"use client";

import {
  useState,
  useEffect,
  useRef,
  useCallback,
  KeyboardEvent,
} from "react";
import {
  getNextTask,
  submitTask,
  skipTask,
  getStats,
  type TaskResponse,
  type StatsResponse,
} from "@/lib/api";
import { Skeleton } from "@/components/ui/skeleton";

function basename(key: string): string {
  return key.split("/").pop() ?? key;
}

export default function DashboardPage() {
  const [task, setTask] = useState<TaskResponse | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [label, setLabel] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [noMoreTasks, setNoMoreTasks] = useState(false);
  const [stats, setStats] = useState<StatsResponse>({
    completed_today: 0,
    total_pending: 0,
  });

  const inputRef = useRef<HTMLInputElement>(null);
  const videoRef = useRef<HTMLVideoElement>(null);

  // Load initial stats
  useEffect(() => {
    getStats()
      .then(setStats)
      .catch(() => {});
  }, []);

  const fetchNextTask = useCallback(async () => {
    setIsLoading(true);
    setLabel("");
    setTask(null);
    setError(null);
    try {
      const next = await getNextTask();
      setTask(next);
      setNoMoreTasks(false);
      // Auto-focus input after task loads
      setTimeout(() => {
        inputRef.current?.focus();
      }, 50);
    } catch (err) {
      if (err instanceof Error && err.message === "NO_TASKS") {
        setNoMoreTasks(true);
      } else {
        setError(
          err instanceof Error ? err.message : "Failed to load next task"
        );
      }
    } finally {
      setIsLoading(false);
    }
  }, []);

  // Fetch first task on mount
  useEffect(() => {
    fetchNextTask();
  }, [fetchNextTask]);

  const handleSubmit = useCallback(async () => {
    if (!label.trim() || !task || isSubmitting) return;
    setIsSubmitting(true);
    setError(null);
    try {
      await submitTask(task.task_id, label.trim());
      setStats((prev) => ({
        ...prev,
        completed_today: prev.completed_today + 1,
      }));
      fetchNextTask();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to submit");
    } finally {
      setIsSubmitting(false);
    }
  }, [label, task, isSubmitting, fetchNextTask]);

  const handleSkip = useCallback(async () => {
    if (!task || isSubmitting) return;
    setError(null);
    try {
      await skipTask(task.task_id);
      fetchNextTask();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to skip");
    }
  }, [task, isSubmitting, fetchNextTask]);

  function handleKeyDown(e: KeyboardEvent<HTMLInputElement>) {
    if (e.key === "Enter") {
      e.preventDefault();
      handleSubmit();
    } else if (e.key === "Escape") {
      e.preventDefault();
      handleSkip();
    }
  }

  return (
    <div className="flex-1 flex flex-col bg-zinc-950 min-h-0">
      {/* Error Toast */}
      {error && (
        <div className="mx-auto mt-4 max-w-2xl w-full px-4">
          <div className="flex items-center gap-2 px-4 py-3 rounded-lg bg-red-950/60 border border-red-800/50 text-red-400 text-sm">
            <svg
              xmlns="http://www.w3.org/2000/svg"
              className="h-4 w-4 shrink-0"
              fill="none"
              viewBox="0 0 24 24"
              stroke="currentColor"
              strokeWidth={2}
            >
              <path
                strokeLinecap="round"
                strokeLinejoin="round"
                d="M12 9v2m0 4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z"
              />
            </svg>
            <span>{error}</span>
            <button
              onClick={() => setError(null)}
              className="ml-auto text-red-400 hover:text-red-300 transition-colors"
            >
              <svg
                xmlns="http://www.w3.org/2000/svg"
                className="h-4 w-4"
                fill="none"
                viewBox="0 0 24 24"
                stroke="currentColor"
                strokeWidth={2}
              >
                <path
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  d="M6 18L18 6M6 6l12 12"
                />
              </svg>
            </button>
          </div>
        </div>
      )}

      {/* Main workspace */}
      <div className="flex-1 flex flex-col items-center justify-center px-4 py-8 gap-6">
        {noMoreTasks ? (
          /* All tasks complete state */
          <div className="text-center max-w-md">
            <div className="inline-flex items-center justify-center w-16 h-16 rounded-full bg-emerald-950/60 border border-emerald-700/40 mb-4">
              <svg
                xmlns="http://www.w3.org/2000/svg"
                className="h-8 w-8 text-emerald-400"
                fill="none"
                viewBox="0 0 24 24"
                stroke="currentColor"
                strokeWidth={2}
              >
                <path
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  d="M9 12l2 2 4-4M7.835 4.697a3.42 3.42 0 001.946-.806 3.42 3.42 0 014.438 0 3.42 3.42 0 001.946.806 3.42 3.42 0 013.138 3.138 3.42 3.42 0 00.806 1.946 3.42 3.42 0 010 4.438 3.42 3.42 0 00-.806 1.946 3.42 3.42 0 01-3.138 3.138 3.42 3.42 0 00-1.946.806 3.42 3.42 0 01-4.438 0 3.42 3.42 0 00-1.946-.806 3.42 3.42 0 01-3.138-3.138 3.42 3.42 0 00-.806-1.946 3.42 3.42 0 010-4.438 3.42 3.42 0 00.806-1.946 3.42 3.42 0 013.138-3.138z"
                />
              </svg>
            </div>
            <h2 className="text-2xl font-bold text-zinc-100 mb-2">
              All tasks complete!
            </h2>
            <p className="text-zinc-400">
              Great work! You&apos;ve annotated all available videos.
            </p>
            <p className="text-zinc-600 text-sm mt-1">
              {stats.completed_today} completed today
            </p>
          </div>
        ) : (
          <>
            {/* Video / Skeleton area */}
            <div className="w-full max-w-4xl flex flex-col items-center gap-3">
              {isLoading ? (
                <div className="w-full relative">
                  <Skeleton className="w-full aspect-video rounded-lg bg-zinc-800/80" />
                  <div className="absolute inset-0 flex items-center justify-center">
                    <div className="flex items-center gap-2 text-zinc-600 text-sm">
                      <svg
                        className="animate-spin h-5 w-5"
                        xmlns="http://www.w3.org/2000/svg"
                        fill="none"
                        viewBox="0 0 24 24"
                      >
                        <circle
                          className="opacity-25"
                          cx="12"
                          cy="12"
                          r="10"
                          stroke="currentColor"
                          strokeWidth="4"
                        />
                        <path
                          className="opacity-75"
                          fill="currentColor"
                          d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z"
                        />
                      </svg>
                      Loading video…
                    </div>
                  </div>
                </div>
              ) : task ? (
                <>
                  <div
                    className={`w-full transition-opacity duration-200 ${
                      isSubmitting ? "opacity-50 pointer-events-none" : "opacity-100"
                    }`}
                  >
                    <video
                      ref={videoRef}
                      key={task.task_id}
                      src={task.video_url}
                      controls
                      autoPlay
                      className="w-full aspect-video rounded-lg shadow-2xl bg-black object-contain"
                    />
                  </div>
                  <p className="text-zinc-500 text-sm font-mono truncate max-w-full px-2">
                    {basename(task.original_key)}
                  </p>
                </>
              ) : null}
            </div>

            {/* Input + Actions */}
            <div className="w-full max-w-xl flex flex-col gap-3">
              <div className="relative">
                <input
                  ref={inputRef}
                  type="text"
                  value={label}
                  onChange={(e) => setLabel(e.target.value)}
                  onKeyDown={handleKeyDown}
                  placeholder="Enter label…"
                  disabled={isLoading || isSubmitting || noMoreTasks}
                  className="w-full rounded-lg bg-zinc-800/80 border border-zinc-700/60 px-4 py-3 text-lg text-zinc-100 placeholder:text-zinc-600 outline-none focus:border-blue-500/70 focus:ring-2 focus:ring-blue-500/20 transition-all disabled:opacity-50 disabled:cursor-not-allowed"
                />
                {isSubmitting && (
                  <div className="absolute inset-0 flex items-center justify-center rounded-lg bg-zinc-800/50">
                    <svg
                      className="animate-spin h-5 w-5 text-blue-400"
                      xmlns="http://www.w3.org/2000/svg"
                      fill="none"
                      viewBox="0 0 24 24"
                    >
                      <circle
                        className="opacity-25"
                        cx="12"
                        cy="12"
                        r="10"
                        stroke="currentColor"
                        strokeWidth="4"
                      />
                      <path
                        className="opacity-75"
                        fill="currentColor"
                        d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z"
                      />
                    </svg>
                  </div>
                )}
              </div>

              {/* Action row */}
              <div className="flex gap-3">
                <button
                  onClick={handleSubmit}
                  disabled={isSubmitting || !label.trim() || isLoading || !task}
                  className="flex-1 h-11 rounded-lg bg-blue-600 hover:bg-blue-700 active:bg-blue-800 text-white font-semibold text-sm transition-colors disabled:opacity-40 disabled:cursor-not-allowed flex items-center justify-center gap-2"
                >
                  {isSubmitting ? (
                    <>
                      <svg
                        className="animate-spin h-4 w-4"
                        xmlns="http://www.w3.org/2000/svg"
                        fill="none"
                        viewBox="0 0 24 24"
                      >
                        <circle
                          className="opacity-25"
                          cx="12"
                          cy="12"
                          r="10"
                          stroke="currentColor"
                          strokeWidth="4"
                        />
                        <path
                          className="opacity-75"
                          fill="currentColor"
                          d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z"
                        />
                      </svg>
                      Submitting…
                    </>
                  ) : (
                    <>
                      <svg
                        xmlns="http://www.w3.org/2000/svg"
                        className="h-4 w-4"
                        fill="none"
                        viewBox="0 0 24 24"
                        stroke="currentColor"
                        strokeWidth={2}
                      >
                        <path
                          strokeLinecap="round"
                          strokeLinejoin="round"
                          d="M5 13l4 4L19 7"
                        />
                      </svg>
                      Submit Label
                      <kbd className="hidden sm:inline-flex items-center px-1.5 py-0.5 rounded bg-blue-700/60 text-blue-200 text-xs font-mono ml-1">
                        Enter
                      </kbd>
                    </>
                  )}
                </button>

                <button
                  onClick={handleSkip}
                  disabled={isSubmitting || isLoading || !task}
                  className="h-11 px-5 rounded-lg border border-zinc-700/60 bg-zinc-800/40 hover:bg-zinc-800 text-zinc-400 hover:text-zinc-300 font-medium text-sm transition-colors disabled:opacity-40 disabled:cursor-not-allowed flex items-center gap-2"
                >
                  <svg
                    xmlns="http://www.w3.org/2000/svg"
                    className="h-4 w-4"
                    fill="none"
                    viewBox="0 0 24 24"
                    stroke="currentColor"
                    strokeWidth={2}
                  >
                    <path
                      strokeLinecap="round"
                      strokeLinejoin="round"
                      d="M13 5l7 7-7 7M5 5l7 7-7 7"
                    />
                  </svg>
                  Skip
                  <kbd className="hidden sm:inline-flex items-center px-1.5 py-0.5 rounded bg-zinc-700/60 text-zinc-400 text-xs font-mono ml-0.5">
                    Esc
                  </kbd>
                </button>
              </div>

              {/* Keyboard hint */}
              <p className="text-center text-zinc-600 text-xs">
                Press{" "}
                <span className="text-zinc-500 font-mono">Enter</span> to
                submit &middot;{" "}
                <span className="text-zinc-500 font-mono">Esc</span> to skip
              </p>
            </div>
          </>
        )}
      </div>

      {/* Stats footer bar */}
      {!noMoreTasks && (
        <div className="border-t border-zinc-800/60 px-6 py-3 flex items-center justify-center gap-6 text-xs text-zinc-600">
          <span>
            <span className="text-emerald-400 font-semibold">
              {stats.completed_today}
            </span>{" "}
            completed today
          </span>
          <span className="text-zinc-700">&bull;</span>
          <span>
            <span className="text-zinc-400 font-semibold">
              {stats.total_pending}
            </span>{" "}
            remaining
          </span>
        </div>
      )}
    </div>
  );
}
