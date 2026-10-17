import type { Metadata } from "next";
import Link from "next/link";

import { CONTACT, LegalPage, Placeholder } from "@/components/marketing/legal-page";
import type { LegalSection } from "@/components/marketing/legal-page";

export const ensureStatic = "navigation";

export const metadata: Metadata = {
  title: "Terms of Use",
  description: "The rules for using Adaptive Study OS, and what its AI can and can't promise.",
};

const SECTIONS: LegalSection[] = [
  {
    id: "about",
    title: "What this is",
    body: (
      <p>
        Adaptive Study OS is a CBSE Class 12 Artificial Intelligence capstone project built by three students. It is
        run by <Placeholder>{CONTACT}</Placeholder> for learning and demonstration, not as a commercial service. By
        creating an account you agree to these terms and to the <Link href="/privacy">Privacy Policy</Link>.
      </p>
    ),
  },
  {
    id: "acceptable-use",
    title: "Using it fairly",
    body: (
      <>
        <p>When you use the app:</p>
        <ul>
          <li>Use your own account, and don&apos;t share your password or sign in as someone else.</li>
          <li>
            Don&apos;t try to break, overload or get around the app&apos;s security, read other students&apos; data, or
            automate sign-in attempts.
          </li>
          <li>
            Only upload files and photos you have the right to use, such as your own notes. Don&apos;t upload copyrighted
            books or papers you aren&apos;t allowed to copy.
          </li>
          <li>
            Don&apos;t upload other people&apos;s personal information, such as classmates&apos; names, marks, phone
            numbers or photos.
          </li>
          <li>Don&apos;t use the app to harass anyone or to store anything harmful or illegal.</li>
        </ul>
      </>
    ),
  },
  {
    id: "your-content",
    title: "Your content stays yours",
    body: (
      <p>
        Notes, files and answers you add remain yours. You let the app store and process them only to run the
        features you use, including sending them to an outside AI service when that is switched on, as the{" "}
        <Link href="/privacy#third-parties">Privacy Policy</Link> describes. You can delete uploaded files at any
        time.
      </p>
    ),
  },
  {
    id: "ai",
    title: "What the AI can and can't promise",
    body: (
      <>
        <ul>
          <li>
            AI-generated answers, revision packs, practice questions, predictions and text read by OCR can be wrong.
            Check them against your textbook, notes and teachers.
          </li>
          <li>
            Ask my notes cites the passages it used, but a cited answer can still misread them. Read the passages.
          </li>
          <li>
            Your study plan, mastery and readiness numbers are study aids. They are not predictions or guarantees of
            your exam results.
          </li>
          <li>
            The next-question predictor was trained on simulated students, so it may not fit you. It only advises
            and doesn&apos;t control your plan.
          </li>
          <li>
            Questions the app generates are practice questions. They are never real past papers and are not a
            forecast of what will be asked.
          </li>
        </ul>
      </>
    ),
  },
  {
    id: "availability",
    title: "Availability",
    body: (
      <p>
        This is a student project. It may be slow, go offline, change, or be shut down at any time, and there is no
        uptime guarantee. Don&apos;t rely on it as the only place you keep your notes; keep your own copies.
      </p>
    ),
  },
  {
    id: "suspension",
    title: "Suspending accounts",
    body: (
      <p>
        An account that breaks these terms, or puts the app or other students at risk, can be suspended or removed
        by <Placeholder>{CONTACT}</Placeholder>.
      </p>
    ),
  },
  {
    id: "changes",
    title: "Changes to these terms",
    body: (
      <p>If these terms change, this page will be updated and the date at the top will change.</p>
    ),
  },
  {
    id: "contact",
    title: "Contact",
    body: (
      <p>
        Questions about these terms, or to report misuse: <Placeholder>{CONTACT}</Placeholder>.
      </p>
    ),
  },
];

export default function TermsPage() {
  return (
    <LegalPage
      title="Terms of Use"
      intro={<p>The rules for using Adaptive Study OS, written to be short and readable.</p>}
      sections={SECTIONS}
    />
  );
}
