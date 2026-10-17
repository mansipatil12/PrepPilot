"use client";

import { useCallback, useEffect, useState } from "react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { api, errorMessage, type Schemas } from "@/lib/api/client";

type Session = Schemas["SessionOut"];

const dateFormat = new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" });

export function SessionsList() {
  const [sessions, setSessions] = useState<Session[] | null>(null);

  const load = useCallback(async () => {
    const { data, error } = await api.GET("/auth/sessions");
    if (error) toast.error(errorMessage(error));
    setSessions(data ?? []);
  }, []);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void load();
  }, [load]);

  async function revoke(id: string) {
    const { error } = await api.DELETE("/auth/sessions/{session_id}", {
      params: { path: { session_id: id } },
    });
    if (error) {
      toast.error(errorMessage(error));
      return;
    }
    toast.success("Signed out of that device");
    void load();
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>Signed-in devices</CardTitle>
        <CardDescription>Sign out of any session you don&apos;t recognise.</CardDescription>
      </CardHeader>
      <CardContent>
        {sessions === null ? (
          <p className="text-sm text-muted-foreground">Loading…</p>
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
