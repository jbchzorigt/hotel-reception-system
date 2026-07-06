// Cleaning tasks (housekeeping queue). Cleaners start/complete; managers assign.

import { apiGet, apiPost } from "./api";

export type CleaningTaskStatus = "pending" | "in_progress" | "completed" | "cancelled";
export type CleaningTaskSource = "checkout" | "manual" | "inspection";

export const TASK_STATUS_LABELS: Record<CleaningTaskStatus, string> = {
  pending: "To do",
  in_progress: "In progress",
  completed: "Done",
  cancelled: "Cancelled",
};

export const TASK_STATUS_STYLE: Record<CleaningTaskStatus, string> = {
  pending: "bg-amber-100 text-amber-800",
  in_progress: "bg-sky-100 text-sky-700",
  completed: "bg-emerald-100 text-emerald-700",
  cancelled: "bg-slate-100 text-slate-500",
};

export interface CleaningTask {
  id: string;
  hotel_id: string;
  room_id: string;
  room_number: string | null;
  stay_id: string | null;
  status: CleaningTaskStatus;
  source: CleaningTaskSource;
  assigned_to_user_id: string | null;
  notes: string | null;
  completed_at: string | null;
  created_at: string;
}

export interface CleaningTaskListResponse {
  items: CleaningTask[];
  total: number;
}

export function listCleaningTasks(hotelId: string): Promise<CleaningTaskListResponse> {
  return apiGet<CleaningTaskListResponse>(`/api/v1/hotels/${hotelId}/cleaning-tasks`);
}

export function getCleaningTask(taskId: string): Promise<CleaningTask> {
  return apiGet<CleaningTask>(`/api/v1/cleaning-tasks/${taskId}`);
}

export function startTask(taskId: string): Promise<CleaningTask> {
  return apiPost<CleaningTask>(`/api/v1/cleaning-tasks/${taskId}/start`);
}

export function completeTask(taskId: string, notes?: string): Promise<CleaningTask> {
  return apiPost<CleaningTask>(`/api/v1/cleaning-tasks/${taskId}/complete`, notes ? { notes } : {});
}
