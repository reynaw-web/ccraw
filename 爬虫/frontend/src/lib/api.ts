import {
  ActiveRollout,
  ActiveTestset,
  DebugTask,
  SiteSummary,
  TaskCreatePayload,
  TaskEvent,
  TaskEvidenceResponse,
  TaskProductResponse,
  TaskRawErrorsResponse,
  TaskReviewsResponse,
} from "@/lib/contracts";

const API_BASE = process.env.NEXT_PUBLIC_API_BASE || "http://127.0.0.1:8011";

export async function fetchActiveRollout(): Promise<ActiveRollout> {
  const response = await fetch(`${API_BASE}/review-crawler/rollouts/active`, {
    cache: "no-store",
  });
  if (!response.ok) {
    throw new Error(`failed to fetch active rollout: ${response.status}`);
  }
  return response.json();
}

export async function fetchActiveTestset(): Promise<ActiveTestset> {
  const response = await fetch(`${API_BASE}/review-crawler/testsets/active`, {
    cache: "no-store",
  });
  if (!response.ok) {
    throw new Error(`failed to fetch active testset: ${response.status}`);
  }
  return response.json();
}

export async function fetchTasks(): Promise<DebugTask[]> {
  const response = await fetch(`${API_BASE}/review-crawler/tasks`, {
    cache: "no-store",
  });
  if (!response.ok) {
    throw new Error(`failed to fetch tasks: ${response.status}`);
  }
  const data = await response.json();
  return data.items ?? [];
}

export async function fetchTask(taskId: string): Promise<DebugTask> {
  const response = await fetch(`${API_BASE}/review-crawler/tasks/${taskId}`, {
    cache: "no-store",
  });
  if (!response.ok) {
    throw new Error(`failed to fetch task ${taskId}: ${response.status}`);
  }
  return response.json();
}

export async function fetchTaskEvents(taskId: string): Promise<TaskEvent[]> {
  const response = await fetch(`${API_BASE}/review-crawler/tasks/${taskId}/events`, {
    cache: "no-store",
  });
  if (!response.ok) {
    throw new Error(`failed to fetch task events ${taskId}: ${response.status}`);
  }
  const data = await response.json();
  return data.events ?? [];
}

export async function fetchTaskProduct(taskId: string): Promise<TaskProductResponse> {
  const response = await fetch(`${API_BASE}/review-crawler/tasks/${taskId}/product`, {
    cache: "no-store",
  });
  if (!response.ok) {
    throw new Error(`failed to fetch task product ${taskId}: ${response.status}`);
  }
  return response.json();
}

export async function fetchTaskReviews(taskId: string, cursor = 0, limit = 20): Promise<TaskReviewsResponse> {
  const params = new URLSearchParams({
    cursor: String(cursor),
    limit: String(limit),
  });
  const response = await fetch(`${API_BASE}/review-crawler/tasks/${taskId}/reviews?${params.toString()}`, {
    cache: "no-store",
  });
  if (!response.ok) {
    throw new Error(`failed to fetch task reviews ${taskId}: ${response.status}`);
  }
  return response.json();
}

export async function fetchTaskEvidence(taskId: string): Promise<TaskEvidenceResponse> {
  const response = await fetch(`${API_BASE}/review-crawler/tasks/${taskId}/evidence`, {
    cache: "no-store",
  });
  if (!response.ok) {
    throw new Error(`failed to fetch task evidence ${taskId}: ${response.status}`);
  }
  return response.json();
}

export async function fetchTaskRawErrors(taskId: string): Promise<TaskRawErrorsResponse> {
  const response = await fetch(`${API_BASE}/review-crawler/tasks/${taskId}/raw-errors`, {
    cache: "no-store",
  });
  if (!response.ok) {
    throw new Error(`failed to fetch task raw errors ${taskId}: ${response.status}`);
  }
  return response.json();
}

export async function createTask(payload: TaskCreatePayload): Promise<DebugTask> {
  const response = await fetch(`${API_BASE}/review-crawler/tasks`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify(payload),
  });
  if (!response.ok) {
    throw new Error(`failed to create task: ${response.status}`);
  }
  return response.json();
}
