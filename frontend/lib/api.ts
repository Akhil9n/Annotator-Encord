const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export interface TaskResponse {
  task_id: string;
  video_url: string;
  original_key: string;
}

export interface StatsResponse {
  completed_today: number;
  total_pending: number;
}

export interface UserResponse {
  id: string;
  username: string;
  role: string;
}

function redirectToLogin() {
  if (typeof window !== "undefined") {
    window.location.href = "/login";
  }
}

async function apiFetch(
  path: string,
  options: RequestInit = {},
  skipAuthRedirect = false
): Promise<Response> {
  const res = await fetch(`${API_BASE}${path}`, {
    credentials: "include",
    headers: {
      "Content-Type": "application/json",
      ...(options.headers ?? {}),
    },
    ...options,
  });

  if (res.status === 401 && !skipAuthRedirect) {
    redirectToLogin();
    throw new Error("Unauthorized – redirecting to login");
  }

  return res;
}

export async function login(username: string, password: string): Promise<void> {
  const body = new URLSearchParams({ username, password });
  const res = await fetch(`${API_BASE}/api/v1/auth/login`, {
    method: "POST",
    credentials: "include",
    headers: { "Content-Type": "application/x-www-form-urlencoded" },
    body: body.toString(),
  });

  if (!res.ok) {
    const data = await res.json().catch(() => ({}));
    throw new Error(data?.detail ?? "Invalid credentials");
  }
}

export async function logout(): Promise<void> {
  await apiFetch("/api/v1/auth/logout", { method: "POST" });
}

export async function getMe(): Promise<UserResponse> {
  const res = await apiFetch("/api/v1/auth/me", {}, true);
  if (!res.ok) {
    if (res.status === 401) {
      redirectToLogin();
      throw new Error("Unauthorized");
    }
    throw new Error("Failed to fetch user info");
  }
  return res.json();
}

export async function getNextTask(): Promise<TaskResponse> {
  const res = await apiFetch("/api/v1/tasks/next");
  if (res.status === 404) {
    throw new Error("NO_TASKS");
  }
  if (!res.ok) {
    throw new Error("Failed to fetch next task");
  }
  return res.json();
}

export async function submitTask(taskId: string, label: string): Promise<void> {
  const res = await apiFetch(`/api/v1/tasks/${taskId}/submit`, {
    method: "POST",
    body: JSON.stringify({ label }),
  });
  if (!res.ok) {
    throw new Error("Failed to submit task");
  }
}

export async function skipTask(taskId: string): Promise<void> {
  const res = await apiFetch(`/api/v1/tasks/${taskId}/skip`, {
    method: "POST",
  });
  if (!res.ok) {
    throw new Error("Failed to skip task");
  }
}

export async function getStats(): Promise<StatsResponse> {
  const res = await apiFetch("/api/v1/tasks/stats");
  if (!res.ok) {
    throw new Error("Failed to fetch stats");
  }
  return res.json();
}
