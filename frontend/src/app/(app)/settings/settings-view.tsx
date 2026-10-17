"use client";

import Link from "next/link";
import { toast } from "sonner";

import { AvailabilityEditor } from "@/components/availability-editor";
import { ErrorBlock, LoadingBlock, PageHeader } from "@/components/common";
import { ProfileForm } from "@/components/profile-form";
import { WeightsEditor } from "@/components/weights-editor";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { api } from "@/lib/api/client";
import { useResource } from "@/lib/use-resource";

export function SettingsView() {
  const student = useResource(() => api.GET("/students/me"));
  if (student.loading && !student.data) return <LoadingBlock />;
  if (student.error) return <ErrorBlock message={student.error} onRetry={student.reload} />;
  const profile = student.data?.profile;

  return (
    <div className="flex flex-col gap-6">
      <PageHeader title="Settings" />
      <Card>
        <CardHeader>
          <CardTitle>
            <h2>Profile</h2>
          </CardTitle>
        </CardHeader>
        <CardContent>
          <ProfileForm
            profile={profile}
            onSaved={() => {
              toast.success("Profile saved");
              void student.reload();
            }}
          />
        </CardContent>
      </Card>
      <Card>
        <CardHeader>
          <CardTitle>
            <h2>Availability</h2>
          </CardTitle>
        </CardHeader>
        <CardContent>
          {profile ? (
            <>
              <AvailabilityEditor />
              <p className="mt-4 text-sm text-muted-foreground">
                Saving changes updates your <Link href="/planner" className="underline underline-offset-4">plan</Link>{" "}
                automatically, from the first day that&apos;s affected.
              </p>
            </>
          ) : (
            <p className="text-muted-foreground">Save your profile first.</p>
          )}
        </CardContent>
      </Card>
      <Card>
        <CardHeader>
          <CardTitle>
            <h2>What the planner prioritises</h2>
          </CardTitle>
        </CardHeader>
        <CardContent>
          <WeightsEditor />
        </CardContent>
      </Card>
    </div>
  );
}
