"use client";

import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { api, errorMessage, type Schemas } from "@/lib/api/client";
import { useResource } from "@/lib/use-resource";

type Session = Schemas["SessionOut"];

const dateFormat = new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" });

export function SessionsList() {
  const resource = useResource(() => api.GET("/auth/sessions"));
  const sessions: Session[] | null = resource.loading && !resource.data ? null : (resource.data ?? []);

  async function revoke(id: string) {
    const { error } = await api.DELETE("/auth/sessions/{session_id}", {
      params: { path: { session_id: id } },
    });
    if (error) {
      toast.error(errorMessage(error));
      return;
    }
    toast.success("Signed out of that device");
    void resource.reload();
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>Signed-in devices</CardTitle>
        <CardDescription>Sign out of any session you don&apos;t recognise.</CardDescription>
      </CardHeader>
      <CardContent>
        {resource.error && <p className="text-sm text-destructive">{resource.error}</p>}
        {sessions === null ? (
          <div className="flex flex-col gap-3" aria-busy="true" aria-label="Loading devices">
            <Skeleton className="h-10 w-full" />
            <Skeleton className="h-10 w-full" />
          </div>
        ) : (
          <ul className="divide-y">
            {sessions.map((s) => (
              <li key={s.id} className="flex flex-wrap items-center justify-between gap-3 py-3">
                <div className="min-w-0">
                  <p className="truncate text-sm font-medium">{s.user_agent ?? "Unknown device"}</p>
                  <p className="text-sm text-muted-foreground">
                    Signed in {dateFormat.format(new Date(s.created_at))}
                    {s.current && " · this device"}
                  </p>
                </div>
                {!s.current && (
                  <Button variant="outline" size="sm" onClick={() => revoke(s.id)}>
                    Sign out
                  </Button>
                )}
              </li>
            ))}
          </ul>
        )}
      </CardContent>
    </Card>
  );
}
