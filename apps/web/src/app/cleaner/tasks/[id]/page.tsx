"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useState } from "react";
import { ArrowLeft } from "lucide-react";

import { ApiError } from "@/lib/api";
import { MinibarCheckSection } from "./MinibarCheckSection";
import {
  TASK_STATUS_LABELS,
  TASK_STATUS_STYLE,
  completeTask,
  getCleaningTask,
  startTask,
} from "@/lib/housekeeping";
import { Banner, Button, Card, Spinner } from "@/components/ui";
import { cn } from "@/lib/utils";

export default function CleanerTaskDetailPage() {
  const params = useParams<{ id: string }>();
  const taskId = params.id;
  const qc = useQueryClient();
  const [notes, setNotes] = useState("");

  const q = useQuery({
    queryKey: ["cleaning-task", taskId],
    queryFn: () => getCleaningTask(taskId),
    enabled: !!taskId,
  });

  const invalidate = () => {
    qc.invalidateQueries({ queryKey: ["cleaning-task", taskId] });
    qc.invalidateQueries({ queryKey: ["cleaning-tasks"] });
  };

  const startMut = useMutation({ mutationFn: () => startTask(taskId), onSuccess: invalidate });
  const completeMut = useMutation({
    mutationFn: () => completeTask(taskId, notes || undefined),
    onSuccess: invalidate,
  });

  const task = q.data;
  const anyErr =
    [startMut.error, completeMut.error].find(Boolean) ?? null;
  const errMsg =
    anyErr instanceof ApiError ? anyErr.message : anyErr ? "Something went wrong." : null;

  return (
    <div className="mx-auto max-w-lg">
      <Link
        href="/cleaner/tasks"
        className="mb-4 inline-flex items-center gap-1 text-sm text-slate-500 hover:text-slate-700"
      >
        <ArrowLeft size={15} /> All tasks
      </Link>

      {q.isError ? (
        <Banner tone="error">Couldn&apos;t load this task.</Banner>
      ) : q.isLoading || !task ? (
        <div className="flex items-center gap-2 py-10 text-sm text-slate-400">
          <Spinner /> Loading…
        </div>
      ) : (
        <Card>
          <div className="flex items-center justify-between">
            <h1 className="text-2xl font-semibold text-slate-900">Room {task.room_number ?? "—"}</h1>
            <span
              className={cn("rounded px-2 py-1 text-xs font-medium", TASK_STATUS_STYLE[task.status])}
            >
              {TASK_STATUS_LABELS[task.status]}
            </span>
          </div>
          <p className="mt-1 text-sm capitalize text-slate-400">{task.source} cleaning</p>

          {errMsg && (
            <div className="mt-4">
              <Banner tone="error">{errMsg}</Banner>
            </div>
          )}

          {task.status === "completed" ? (
            <div className="mt-6 space-y-2">
              <Banner tone="success">This room is clean. Nice work!</Banner>
              {task.notes && <p className="text-sm text-slate-500">Notes: {task.notes}</p>}
            </div>
          ) : (
            <div className="mt-6 space-y-5">
              {/* Step 1: start */}
              {task.status === "pending" && (
                <Button loading={startMut.isPending} onClick={() => startMut.mutate()}>
                  Start cleaning
                </Button>
              )}

              {/* Step 2: in progress → minibar check + complete */}
              {task.status === "in_progress" && (
                <>
                  <MinibarCheckSection roomId={task.room_id} />

                  <div>
                    <label htmlFor="notes" className="mb-1 block text-sm font-medium text-slate-700">
                      Notes (optional)
                    </label>
                    <textarea
                      id="notes"
                      rows={2}
                      value={notes}
                      onChange={(e) => setNotes(e.target.value)}
                      className="w-full rounded-md border border-slate-300 bg-white px-3 py-2 text-sm outline-none focus:border-indigo-400 focus:ring-2 focus:ring-indigo-100"
                    />
                  </div>

                  <Button
                    variant="primary"
                    loading={completeMut.isPending}
                    onClick={() => completeMut.mutate()}
                  >
                    Mark room clean
                  </Button>
                </>
              )}
            </div>
          )}
        </Card>
      )}
    </div>
  );
}
