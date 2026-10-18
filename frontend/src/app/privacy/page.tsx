import type { Metadata } from "next";
import Link from "next/link";

import { CONTACT, LegalPage, Placeholder } from "@/components/marketing/legal-page";
import type { LegalSection } from "@/components/marketing/legal-page";

export const ensureStatic = "navigation";

export const metadata: Metadata = {
  title: "Privacy Policy",
  description: "What PrepPilot collects, why, who else sees it, and how to remove it.",
};

const SECTIONS: LegalSection[] = [
  {
    id: "who",
    title: "Who runs this app",
    body: (
      <>
        <p>
          PrepPilot was built by a team of three students as a CBSE Class 12 Artificial Intelligence
          capstone project. The copy of the app you are using is run by <Placeholder>{CONTACT}</Placeholder>, who
          can see the data stored on its server and is the person to contact about it.
        </p>
      </>
    ),
  },
  {
    id: "collect",
    title: "What we collect",
    body: (
      <>
        <p>Only what you type in, upload or do in the app, plus what is needed to keep you signed in.</p>
        <h3>Your account</h3>
        <ul>
          <li>Your email address (stored in lower case) and the name you choose to display.</li>
          <li>
            Your password, but only as an Argon2id hash. The app never stores the password itself and can&apos;t
            show it to anyone.
          </li>
        </ul>
        <h3>Sign-in sessions</h3>
        <ul>
          <li>
            For each device you sign in on: a hash of the session token, your browser&apos;s user-agent text (the
            short description of the browser and device it sends, cut to 255 characters), and when the session
            started, expires and was signed out.
          </li>
        </ul>
        <h3>Your profile, syllabus, exams and availability</h3>
        <ul>
          <li>Academic level, board, exam type, preferred language and time zone.</li>
          <li>
            Study-time budget, preferred study windows, regular commitments (with the titles you give them) and
            days off (with an optional reason).
          </li>
          <li>
            Subjects, chapters, topics, prerequisites, weightage, exam names, dates and notes, and any self-ratings
            you give a topic.
          </li>
        </ul>
        <h3>Quiz answers</h3>
        <ul>
          <li>
            Each answer you choose, whether it was right, how confident you said you were, how long you took and
            when you answered. Mock-test timing too.
          </li>
          <li>The mastery and readiness estimates the app works out from these.</li>
        </ul>
        <h3>Study events and plans</h3>
        <ul>
          <li>
            Your plans and their versions, each task and whether you completed or skipped it, the minutes you
            report and any note you add.
          </li>
          <li>
            Revision schedules and recall results, weekly goals, weekly summaries, rescue sessions, warnings
            that you are falling behind, and the recovery suggestions you accepted or declined.
          </li>
          <li>Video learning sessions: the videos you picked (title, channel and link) and notes you write.</li>
        </ul>
        <h3>Mistakes</h3>
        <ul>
          <li>Questions you got wrong, the answer you chose, the category and note you give each mistake, and its review history.</li>
        </ul>
        <h3>Uploaded files</h3>
        <ul>
          <li>
            PDF, text and Markdown files you upload (up to 10 MB each by default). The original file is saved on
            the server under a random name, with its size, a SHA-256 fingerprint and the text extracted from it.
            Scanned PDF pages may be read by OCR.
          </li>
          <li>Revision packs and practice questions made from a file.</li>
        </ul>
        <h3>Photos of handwritten notes</h3>
        <ul>
          <li>
            A photo is processed on the server (OpenCV and Tesseract OCR) to read your writing. It is not stored
            unless you tick the option to save it. If you do, the photo and its recognised text are kept as one of
            your study materials.
          </li>
        </ul>
        <h3>Questions you ask your notes</h3>
        <ul>
          <li>Questions asked in Ask my notes are answered and not saved.</li>
        </ul>
        <h3>Sharing links</h3>
        <ul>
          <li>
            For each link you create: a hash of the link&apos;s secret, the label you give it, whether scores are
            included, and when it was created, last viewed and revoked.
          </li>
        </ul>
        <h3>Server logs and limits</h3>
        <ul>
          <li>
            Each request is logged with its method, web address path, result code, duration and a random request
            id. Your IP address is not written to these logs.
          </li>
          <li>
            To slow down password guessing, the server keeps your IP address (and, when you sign in, your email) in
            memory for about a minute. This is never saved to the database.
          </li>
        </ul>
      </>
    ),
  },
  {
    id: "why",
    title: "Why we use it",
    body: (
      <>
        <p>
          To build your study plan and adapt it as you learn: to work out which topics you know, schedule them
          around your exams and free time, remind you of revision, and show you your own progress.
        </p>
        <p>
          Your data is not sold, not used for advertising and not used to compare you with other students. There
          are no rankings.
        </p>
      </>
    ),
  },
  {
    id: "security",
    title: "How it is protected",
    body: (
      <ul>
        <li>Passwords are hashed with Argon2id, a slow hash designed to resist guessing.</li>
        <li>
          You stay signed in with a random token kept in an httpOnly cookie, which the page&apos;s JavaScript
          can&apos;t read. The server stores only a SHA-256 hash of it, so a copy of the database can&apos;t be used
          to sign in as you.
        </li>
        <li>
          Sessions can be revoked one device at a time from your account page, and signing out ends the session
          on the server straight away. Sessions expire after 14 days by default.
        </li>
        <li>
          Sign-up and sign-in are rate-limited (by default 10 attempts a minute from one address, and sign-in also
          per email address).
        </li>
        <li>
          Your records belong to your account. Asking for another student&apos;s record gets &ldquo;not
          found&rdquo;, so other students can&apos;t even tell it exists.
        </li>
      </ul>
    ),
  },
  {
    id: "third-parties",
    title: "Services outside this app",
    body: (
      <>
        <p>
          Two outside services can be switched on by whoever runs the server. If neither is on, nothing you enter
          leaves the server, and the app shows a &ldquo;Demo mode&rdquo; notice.
        </p>
        <h3>OpenRouter (only when an OpenRouter API key is configured)</h3>
        <p>When AI is on, these requests go to OpenRouter&apos;s API, which passes them to the configured AI model&apos;s provider:</p>
        <ul>
          <li>
            Ask my notes: your question, and the five passages from your notes that best match it, with their file
            names and page numbers. If you choose to compare with an answer without notes, just your question.
          </li>
          <li>
            Revision packs: the text extracted from that file (up to 60,000 characters by default), your academic
            level and the name of its linked topic.
          </li>
          <li>
            Question generation: the topic&apos;s name and description and your academic level, plus up to 20,000
            characters of the file&apos;s text when questions are made from a file.
          </li>
        </ul>
        <p>
          Your email, password, display name and quiz history are not sent. Photos of handwritten notes are not sent
          either (OCR runs on the server), but the recognised text of a photo you saved is treated like any other
          note. OpenRouter and the model provider handle what they receive under their own terms and privacy policies.
        </p>
        <h3>YouTube (only when a YouTube API key is configured)</h3>
        <ul>
          <li>
            Video search: the server sends the YouTube Data API the topic name, subject name, your academic level
            and preferred language. Not your name or email. Results are cached on the server for up to a week and
            reused for anyone searching the same thing.
          </li>
          <li>
            In your browser: video thumbnails load from <code>i.ytimg.com</code> and videos are embedded from{" "}
            <code>youtube-nocookie.com</code>, YouTube&apos;s privacy-enhanced embed. Google can see your IP address
            when these load, and YouTube&apos;s own privacy policy applies when you play a video.
          </li>
        </ul>
        <p>No other outside services are used. Fonts are served by this app, not loaded from another site.</p>
      </>
    ),
  },
  {
    id: "training",
    title: "AI model training",
    body: (
      <>
        <p>
          The next-question predictor was trained on simulated student data: pretend students generated by a
          program. The training dataset in the project contains only simulated rows.
        </p>
        <p>
          The team has a script that can add real answers from the database, but only when someone on the team runs
          it on purpose with a special option. Real rows replace each student&apos;s id with a salted hash and
          contain no names or emails. They do contain subject and topic names, question difficulty, whether the
          answer was right, confidence, self-rating, time taken and when it was answered.
        </p>
        <p>
          Real classmates&apos; answers will only be used with their consent (and a parent&apos;s or guardian&apos;s
          for anyone under 18). The script can&apos;t check consent by itself, so this is a rule the team follows when
          running it.
        </p>
      </>
    ),
  },
  {
    id: "cookies",
    title: "Cookies and browser storage",
    body: (
      <>
        <p>The app sets one cookie:</p>
        <ul>
          <li>
            <code>aso_session</code>: keeps you signed in. httpOnly, SameSite=Lax, valid for 14 days by default,
            and marked Secure when the server runs over HTTPS. It is removed when you sign out.
          </li>
        </ul>
        <p>
          There are no advertising, tracking or analytics cookies, and no analytics scripts. The app doesn&apos;t keep
          your study data in your browser&apos;s storage. Your theme choice (light, dark or system) is saved in your
          browser&apos;s local storage under the key <code>theme</code>; it stays on your device and is never sent to
          the server.
        </p>
      </>
    ),
  },
  {
    id: "sharing",
    title: "Sharing links",
    body: (
      <>
        <p>
          You can give a study partner or parent a read-only link to your weekly progress. Sharing is off until you
          create a link, and you can revoke a link at any time, after which it stops working.
        </p>
        <p>Anyone with the link can see, without signing in:</p>
        <ul>
          <li>your first name;</li>
          <li>
            this week&apos;s planned and completed study minutes, completion rate, days studied and weekly-goal
            progress;
          </li>
          <li>your completion rate for each of the last six weeks, including this one;</li>
          <li>quiz titles, dates and scores, but only if you chose to include scores when making the link.</li>
        </ul>
        <p>
          Links don&apos;t expire on their own, so revoke the ones you no longer need. The secret part of the link is
          left out of the server&apos;s request log.
        </p>
      </>
    ),
  },
  {
    id: "retention",
    title: "Keeping and deleting your data",
    body: (
      <>
        <p>Your data is kept while your account exists. Nothing is deleted automatically. You can:</p>
        <ul>
          <li>sign out, or sign out other devices from your account page;</li>
          <li>
            delete an uploaded file, which removes the file, its extracted text and its revision packs (practice
            questions already made from it stay in your question bank);
          </li>
          <li>delete subjects, chapters, topics and exams, and remove videos you linked to a topic;</li>
          <li>discard a quiz you haven&apos;t submitted (submitted quizzes are kept as evidence for your plan);</li>
          <li>revoke sharing links, and reset your planner weights.</li>
        </ul>
        <p>
          The app has no button to delete your whole account or download your data. To ask for either, contact{" "}
          <Placeholder>{CONTACT}</Placeholder>.
        </p>
      </>
    ),
  },
  {
    id: "age",
    title: "Children and age",
    body: (
      <p>
        The app is made for students preparing for board exams, usually aged 16 to 18. It doesn&apos;t ask your age.
        If you are under 18, use it with a parent&apos;s or guardian&apos;s awareness, and show them this policy.
      </p>
    ),
  },
  {
    id: "location",
    title: "Where your data is stored",
    body: (
      <p>
        In a PostgreSQL database and a file folder on the server run by <Placeholder>{CONTACT}</Placeholder>, located
        in <Placeholder>[server location]</Placeholder>. Data sent to OpenRouter or YouTube (see section 5) is handled
        on their servers.
      </p>
    ),
  },
  {
    id: "changes",
    title: "Changes to this policy",
    body: (
      <p>
        If the way the app handles data changes, this page will be updated and the date at the top will change. If a new
        outside service is added, it will be listed in section 5.
      </p>
    ),
  },
  {
    id: "contact",
    title: "Contact",
    body: (
      <p>
        Questions, or a request to see, correct or delete your data: <Placeholder>{CONTACT}</Placeholder>. See also
        the <Link href="/terms">Terms of Use</Link>.
      </p>
    ),
  },
];

export default function PrivacyPage() {
  return (
    <LegalPage
      title="Privacy Policy"
      intro={
        <p>
          This page explains, in plain language, what PrepPilot stores about you, why, who else can see it,
          and what you can do about it. It describes how the app&apos;s code actually behaves.
        </p>
      }
      sections={SECTIONS}
    />
  );
}
