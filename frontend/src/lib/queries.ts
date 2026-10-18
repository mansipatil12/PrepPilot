"use client";

import { api } from "@/lib/api/client";
import { todayIso } from "@/lib/format";
import { fetchCached, prefetch, type Result } from "@/lib/query-cache";
import { useResource, type ResourceOptions } from "@/lib/use-resource";

/*
 * Shared GET queries: one cache key per endpoint, so a page, a prefetch on hover and a second
 * component asking for the same data all share one request.
 */

export type Query<T> = { key: string; load: () => Promise<Result<T>>; maxAge?: number };

function query<T>(key: string, load: () => Promise<Result<T>>, maxAge?: number): Query<T> {
  return { key, load, maxAge };
}

const TEN_MINUTES = 10 * 60_000;

export const queries = {
  // Rarely changes: written by the training pipeline, not by students.
  modelReport: query("ml/model-report", () => api.GET("/ml/model-report"), TEN_MINUTES),
  providers: query("providers/status", () => api.GET("/providers/status"), TEN_MINUTES),
  predictions: query("ml/predictions", () => api.GET("/ml/predictions")),
  readiness: query("readiness", () => api.GET("/readiness")),
  materials: query("materials", () => api.GET("/materials")),
  syllabus: query("syllabus", () => api.GET("/syllabus")),
  subjects: query("subjects", () => api.GET("/subjects")),
  exams: query("exams", () => api.GET("/exams")),
  assessments: query("assessments", () => api.GET("/assessments")),
  weekly: query("weekly-review", () => api.GET("/weekly-review")),
  behavior: query("analytics/behavior", () => api.GET("/analytics/behavior")),
  streak: query("study-streak", () => api.GET("/study-streak")),
  student: query("students/me", () => api.GET("/students/me")),
};

/** Load a shared query, with the usual `useResource` behaviour. */
export function useQuery<T>(q: Query<T>, options: Omit<ResourceOptions, "key" | "maxAge"> = {}) {
  return useResource(q.load, { key: q.key, maxAge: q.maxAge, ...options });
}

/** Resolve a shared query through the cache (inside a composite `load`). */
export function cached<T>(q: Query<T>): Promise<Result<T>> {
  return fetchCached(q.key, q.load, { maxAge: q.maxAge });
}

/**
 * Mark overdue tasks as missed (and adapt the plan) once per day per tab, as the backend
 * expects when the app opens. Any change it makes invalidates the cache, which also clears
 * this entry, so the next caller syncs again and sees the new state.
 */
export function syncPlan(): Promise<{ backlog: boolean; changed: boolean }> {
  return fetchCached(
    `study-plans/sync:${todayIso()}`,
    async () => {
      const { data } = await api.POST("/study-plans/sync");
      return { data: { backlog: Boolean(data?.backlog), changed: Boolean(data?.adapted || data?.backlog) } };
    },
    { maxAge: Infinity },
  ).then((r) => r.data ?? { backlog: false, changed: false });
}

/** Composite queries for pages that need several endpoints at once. */
export const pageQueries = {
  materials: query("page:materials", async () => {
    const [materials, syllabus] = await Promise.all([cached(queries.materials), cached(queries.syllabus)]);
    if (materials.error || syllabus.error) return { error: materials.error ?? syllabus.error };
    return { data: { materials: materials.data!, subjects: syllabus.data!.subjects } };
  }),
  assessments: query("page:assessments", async () => {
    const [syllabus, assessments] = await Promise.all([cached(queries.syllabus), cached(queries.assessments)]);
    if (syllabus.error || assessments.error) return { error: syllabus.error ?? assessments.error };
    return { data: { subjects: syllabus.data!.subjects, assessments: assessments.data! } };
  }),
};

/** Data each page needs first, warmed when its link is hovered or focused. */
const ROUTE_DATA: Record<string, Query<unknown>[]> = {
  "/dashboard": [queries.readiness, queries.predictions, queries.weekly, queries.behavior, queries.streak],
  "/model-lab": [queries.modelReport],
  "/ask": [queries.materials],
  "/handwritten": [queries.syllabus],
  "/materials": [pageQueries.materials],
  "/assessments": [pageQueries.assessments],
  "/syllabus": [queries.syllabus],
};

export function prefetchRoute(href: string): void {
  for (const q of ROUTE_DATA[href] ?? []) prefetch(q.key, q.load, q.maxAge);
}
