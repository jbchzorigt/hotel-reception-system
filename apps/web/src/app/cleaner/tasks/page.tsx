"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";

import { HotelPicker, useActiveHotel } from "@/components/HotelPicker";
import {
  TASK_STATUS_LABELS,
  TASK_STATUS_STYLE,
  listCleaningTasks,
  type CleaningTask,
} from "@/lib/housekeeping";
import { Banner, Card, PageHeader, Spinner } from "@/components/ui";
import { cn } from "@/lib/utils";

function TaskCardLink({ task }: { task: CleaningTask }) {
  return (
    <Link
      href={`/cleaner/tasks/${task.id}`}
      className="flex items-center justify-between gap-3 rounded-lg border border-slate-200 bg-white px-4 py-3 shadow-sm transition hover:border-slate-300 hover:bg-slate-50"
    >
      <div>
        <div className="text-base font-semibold text-slate-800">Room {task.room_number ?? "—"}</div>
        <div className="text-xs capitalize text-slate-400">{task.source} · cleaning</div>
      </div>
      <span className={cn("rounded px-2 py-1 text-xs font-medium", TASK_STATUS_STYLE[task.status])}>
        {TASK_STATUS_LABELS[task.status]}
      </span>
    </Link>
  );
}

export default function CleanerTasksPage() {
  const { hotelId, hotels, isLoading, isError, select } = useActiveHotel();

  const q = useQuery({
    queryKey: ["cleaning-tasks", hotelId],
    queryFn: () => listCleaningTasks(hotelId),
    enabled: !!hotelId,
  });

  const tasks = q.data?.items ?? [];
  const active = tasks.filter((t) => t.status === "pending" || t.status === "in_progress");
  const done = tasks.filter((t) => t.status === "completed").slice(0, 10);

  return (
    <div className="mx-auto max-w-2xl">
      <PageHeader
        eyebrow="Housekeeping"
        title="My tasks"
        description="Rooms that need cleaning."
        actions={
          !isError && (
            <HotelPicker hotelId={hotelId} hotels={hotels} isLoading={isLoading} onSelect={select} />
          )
        }
      />

      {isError ? (
        <Banner tone="error">Couldn&apos;t load your hotels. Try signing in again.</Banner>
      ) : !isLoading && hotels.length === 0 ? (
        <Banner tone="info">Your account isn&apos;t assigned to any hotel yet.</Banner>
      ) : q.isError ? (
        <Banner tone="error">Couldn&apos;t load tasks.</Banner>
      ) : q.isLoading ? (
        <div className="flex items-center gap-2 py-10 text-sm text-slate-400">
          <Spinner /> Loading…
        </div>
      ) : (
        <div className="space-y-6">
          <section>
            <h2 className="mb-2 text-xs font-semibold uppercase tracking-widest text-slate-500">
              To do <span className="tabular-nums text-slate-400">{active.length}</span>
            </h2>
            {active.length === 0 ? (
              <Card className="py-10 text-center text-sm text-slate-400">
                All caught up — no rooms to clean.
              </Card>
            ) : (
              <div className="space-y-2">
                {active.map((t) => (
                  <TaskCardLink key={t.id} task={t} />
                ))}
              </div>
            )}
          </section>

          {done.length > 0 && (
            <section>
              <h2 className="mb-2 text-xs font-semibold uppercase tracking-widest text-slate-500">
                Recently done
              </h2>
              <div className="space-y-2 opacity-70">
                {done.map((t) => (
                  <TaskCardLink key={t.id} task={t} />
                ))}
              </div>
            </section>
          )}
        </div>
      )}
    </div>
  );
}
