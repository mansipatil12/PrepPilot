import type { Metadata } from "next";
import Link from "next/link";

import { HeroActions } from "@/components/marketing/hero-actions";
import { PlanSpecimen } from "@/components/marketing/plan-specimen";
import { SiteFooter } from "@/components/marketing/site-footer";
import { SiteHeader } from "@/components/marketing/site-header";

// The whole page is prerendered at build time; the build fails if anything makes it dynamic.
export const ensureStatic = "navigation";

export const metadata: Metadata = {
  title: { absolute: "Adaptive Study OS" },
  description:
    "A study plan for board exams that adapts to what you can actually show you know. A CBSE Class 12 AI capstone project.",
};

const STEPS = [
  {
    title: "Set your syllabus and exams",
    body: "Add your subjects, chapters and exam dates, and the hours you can study on weekdays and weekends.",
  },
  {
    title: "Take a short diagnostic",
    body: "A few questions per topic, with how sure you are and how long you took. Rating yourself is optional; answers count for more.",
  },
  {
    title: "Get a day-wise plan",
    body: "Each day fits the time you have. Every task says why it is there: a weak topic, an exam coming up, or a revision that is due.",
  },
  {
    title: "Watch it adapt",
    body: "Quizzes, skipped tasks and missed days update the plan, and it shows you what changed and why.",
  },
];

const FEATURES = [
  {
    title: "The adaptive planner",
    concept: "Rule-based AI",
    body: "Scores every topic on exam weightage, how much you have shown you know, how close the exam is, difficulty, prerequisites, time needed, past mistakes and the risk of forgetting. The weights are visible and you can change them.",
    limits: "It follows rules, not a trained model, so every decision can be explained.",
  },
  {
    title: "The next-question predictor",
    concept: "Supervised learning",
    body: "Predicts whether you will get the next question on a topic right. A logistic regression, a decision tree and a small neural network were trained on simulated student data and compared against the planner's original formula on students they had never seen.",
    limits: "Advisory only. It shows a prediction and its reasons; the planner still uses the rules.",
  },
  {
    title: "Ask my notes",
    concept: "Retrieval-augmented generation",
    body: "Finds the passages in your own uploaded notes that best match your question, then answers only from them, citing each passage. If your notes don't cover it, it says so instead of guessing.",
    limits: "Grounding reduces made-up answers but doesn't remove them, so check the cited passages.",
  },
  {
    title: "Reading handwritten notes",
    concept: "Computer vision",
    body: "OpenCV cleans up a photo of your notes (greyscale, threshold, straighten), Tesseract OCR reads the words, and the app checks which key terms of the topic you covered. You see every stage.",
    limits: "OCR is trained mostly on print and will misread some handwriting.",
  },
];

const PRIVACY_POINTS = [
  "Your data is used to build and adapt your plan, and nothing else. There are no ads, no analytics and no tracking cookies.",
  "Passwords are stored only as Argon2id hashes, and you can sign out any device from your account page.",
  "Note text goes to Anthropic's API, and video searches to YouTube, only if the server has those services turned on. Otherwise the app shows “Demo mode” and nothing leaves the server.",
  "Sharing is off unless you make a link, and photos of handwritten notes are not kept unless you choose to save them.",
];

const sectionClass = "mx-auto w-full max-w-6xl px-4 sm:px-6";
const h2Class = "text-2xl font-semibold tracking-tight text-balance sm:text-3xl";

export default function Home() {
  return (
    <>
      <SiteHeader />
      <main id="main" className="flex flex-1 flex-col gap-24 pb-24 sm:gap-32">
        <section aria-labelledby="hero-title" className={`${sectionClass} pt-12 sm:pt-20`}>
          <div className="grid items-center gap-12 lg:grid-cols-[1.1fr_1fr] lg:gap-16">
            <div className="flex flex-col gap-6">
              <h1
                id="hero-title"
                className="max-w-[16ch] text-4xl leading-[1.05] font-semibold tracking-tight text-balance sm:text-6xl"
              >
                A study plan that adapts to what you can actually show you know.
              </h1>
              <p className="max-w-[52ch] text-lg text-muted-foreground">
                Adaptive Study OS turns your syllabus, exam dates and free hours into a day-wise plan, then
                moves your time towards the topics your quiz answers say you haven&apos;t learned yet.
              </p>
              <HeroActions />
            </div>
            <PlanSpecimen />
          </div>
        </section>

        <section aria-labelledby="problem-title" className={sectionClass}>
          <div className="grid gap-6 lg:grid-cols-[1fr_2fr] lg:gap-16">
            <h2 id="problem-title" className={h2Class}>
              The weeks before board exams go fast
            </h2>
            <div className="flex max-w-[65ch] flex-col gap-4 text-lg">
              <p>
                There is a fixed number of days and a long syllabus. It is tempting to spend them re-reading
                the chapters that already feel comfortable, because that feels productive.
              </p>
              <p className="text-muted-foreground">
                Feeling sure and being right are not the same thing. This app asks you to show what you know
                with short quizzes, and plans around the answers rather than around your guesses.
              </p>
            </div>
          </div>
        </section>

        <section aria-labelledby="how-title" className={sectionClass}>
          <h2 id="how-title" className={h2Class}>
            How it works
          </h2>
          <ol className="mt-10 grid gap-10 sm:grid-cols-2 lg:grid-cols-4 lg:gap-8">
            {STEPS.map((step, i) => (
              <li key={step.title} className="flex flex-col gap-3 border-t-2 border-foreground pt-4">
                <span aria-hidden="true" className="text-3xl font-semibold tabular-nums">
                  {i + 1}
                </span>
                <h3 className="text-lg font-semibold">{step.title}</h3>
                <p className="text-muted-foreground">{step.body}</p>
              </li>
            ))}
          </ol>
        </section>

        <section aria-labelledby="ai-title" className={sectionClass}>
          <div className="flex max-w-[65ch] flex-col gap-4">
            <h2 id="ai-title" className={h2Class}>
              The AI inside, explained simply
            </h2>
            <p className="text-lg text-muted-foreground">
              Four parts of the app use AI, each in a different way. Here is what each one does and where it can
              go wrong.
            </p>
          </div>
          <div className="mt-10 grid gap-4 md:grid-cols-2">
            {FEATURES.map((f) => (
              <article key={f.title} className="flex flex-col gap-3 rounded-xl border bg-card p-6 text-card-foreground">
                <h3 className="text-xl font-semibold tracking-tight">{f.title}</h3>
                <p className="text-sm text-muted-foreground">Concept: {f.concept}</p>
                <p>{f.body}</p>
                <p className="mt-auto border-t pt-3 text-sm text-muted-foreground">
                  <span className="font-medium text-foreground">Limits:</span> {f.limits}
                </p>
              </article>
            ))}
          </div>
        </section>

        <section aria-labelledby="sdg-title" className={sectionClass}>
          <div className="grid gap-6 lg:grid-cols-[1fr_2fr] lg:gap-16">
            <h2 id="sdg-title" className={h2Class}>
              Built for SDG 4: Quality Education
            </h2>
            <div className="flex max-w-[65ch] flex-col gap-4 text-lg">
              <p>
                The UN&apos;s Sustainable Development Goal 4 asks for effective learning outcomes (target 4.1) and
                relevant skills (target 4.4). This project aims at both in a small way: it helps a student spend
                limited time on what they have not learned yet.
              </p>
              <p className="text-muted-foreground">
                It also runs without any paid AI service. With nothing configured it uses a seeded question bank
                and rule-based summaries, so using it doesn&apos;t depend on paying for an AI subscription.
              </p>
            </div>
          </div>
        </section>

        <section aria-labelledby="privacy-title" className={sectionClass}>
          <div className="grid gap-6 lg:grid-cols-[1fr_2fr] lg:gap-16">
            <h2 id="privacy-title" className={h2Class}>
              Your data, in short
            </h2>
            <div className="flex max-w-[65ch] flex-col gap-6">
              <ul className="flex list-disc flex-col gap-3 pl-5 text-lg marker:text-muted-foreground">
                {PRIVACY_POINTS.map((p) => (
                  <li key={p}>{p}</li>
                ))}
              </ul>
              <p>
                <Link
                  href="/privacy"
                  className="rounded-sm font-medium underline underline-offset-4 outline-none focus-visible:ring-3 focus-visible:ring-ring/50"
                >
                  Read the full privacy policy
                </Link>
              </p>
            </div>
          </div>
        </section>
      </main>
      <SiteFooter />
    </>
  );
}
