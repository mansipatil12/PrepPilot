"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { toast } from "sonner";

import { AvailabilityEditor } from "@/components/availability-editor";
import { LoadingBlock } from "@/components/common";
import { ExamsEditor } from "@/components/exams-editor";
import { ProfileForm } from "@/components/profile-form";
import { SelfRatingList } from "@/components/self-rating-list";
import { SyllabusEditor } from "@/components/syllabus/syllabus-editor";
import { Button } from "@/components/ui/button";
import { api, errorMessage } from "@/lib/api/client";
import { useResource } from "@/lib/use-resource";
import { cn } from "@/lib/utils";

const STEPS = [
  { title: "About you", description: "Tell us what you're preparing for." },
  { title: "Syllabus", description: "Subjects, chapters and topics. Start from the sample or add your own." },
  { title: "Exam dates", description: "The planner works back from these." },
  { title: "Study time", description: "Be realistic: the plan will never go over these limits." },
  {
    title: "Self-check",
    description:
      "How well do you think you know each topic? This is just your view: the diagnostic measures what you can actually do.",
  },
];

export function OnboardingWizard() {
  const router = useRouter();
  const [step, setStep] = useState(0);
  const student = useResource(() => api.GET("/students/me"));
  const [finishing, setFinishing] = useState(false);

  if (student.loading && !student.data) return <LoadingBlock />;
  const profile = student.data?.profile;
  const current = STEPS[step];

  async function finish() {
    setFinishing(true);
    const { error } = await api.PATCH("/students/me", { body: { onboarding_completed: true } });
    setFinishing(false);
    if (error) {
      toast.error(errorMessage(error));
      return;
    }
    toast.success("You're set up! Next, a short diagnostic.");
    router.push("/assessments");
  }

  return (
    <div className="flex flex-col gap-6">
      <nav aria-label="Setup progress">
        <ol className="flex flex-wrap gap-2">
          {STEPS.map((s, i) => (
            <li key={s.title}>
              <button
                type="button"
                disabled={i > 0 && !profile}
                onClick={() => setStep(i)}
                aria-current={i === step ? "step" : undefined}
                className={cn(
                  "rounded-full border px-3 py-1 text-sm disabled:opacity-50",
                  i === step ? "border-primary bg-primary text-primary-foreground" : "hover:bg-muted",
                )}
              >
                {i + 1}. {s.title}
              </button>
            </li>
          ))}
        </ol>
      </nav>

      <div>
        <h1 className="text-2xl font-semibold tracking-tight">{current.title}</h1>
        <p className="mt-1 text-muted-foreground">{current.description}</p>
      </div>

      {step === 0 && (
        <ProfileForm
          profile={profile}
          submitLabel="Save and continue"
          onSaved={async () => {
            await student.reload();
            setStep(1);
          }}
        />
      )}
      {step === 1 && <SyllabusEditor />}
      {step === 2 && <ExamsEditor />}
      {step === 3 && <AvailabilityEditor />}
      {step === 4 && <SelfRatingList />}

      {step > 0 && (
        <div className="flex flex-wrap gap-3 border-t pt-4">
          <Button variant="outline" onClick={() => setStep(step - 1)}>
            Back
          </Button>
          {step < STEPS.length - 1 ? (
            <Button onClick={() => setStep(step + 1)}>Continue</Button>
          ) : (
            <Button onClick={finish} disabled={finishing}>
              {finishing ? "Finishing…" : "Finish setup"}
            </Button>
          )}
        </div>
      )}
    </div>
  );
}
