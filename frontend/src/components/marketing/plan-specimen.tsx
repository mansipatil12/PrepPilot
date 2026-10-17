/**
 * A static, illustrative picture of one day's plan changing after a diagnostic. It is labelled as
 * an example and contains no real student data.
 */

type Row = {
  topic: string;
  before: number;
  after: number;
  reason: string;
};

const ROWS: Row[] = [
  {
    topic: "Electrostatics",
    before: 60,
    after: 15,
    reason: "You got 5 of 5 diagnostic questions right, so a full lesson becomes a quick revision.",
  },
  {
    topic: "Probability",
    before: 45,
    after: 75,
    reason: "You rated it 4 out of 5, but got 1 of 5 right. The evidence wins.",
  },
  {
    topic: "Haloalkanes",
    before: 45,
    after: 45,
    reason: "Not assessed yet. Kept as planned, with a short quiz at the end.",
  },
];

function minutes(n: number) {
  return `${n} min`;
}

export function PlanSpecimen() {
  return (
    <figure className="flex flex-col gap-3">
      <div className="rounded-2xl border bg-card text-card-foreground shadow-xs">
        <div className="flex items-baseline justify-between gap-4 border-b px-5 py-4">
          <p className="font-medium">Tuesday</p>
          <p className="text-sm text-muted-foreground">2 h 15 min available</p>
        </div>
        <ul className="divide-y">
          {ROWS.map((row) => {
            const changed = row.before !== row.after;
            return (
              <li key={row.topic} className="flex flex-col gap-1.5 px-5 py-4">
                <div className="flex items-baseline justify-between gap-4">
                  <span className="font-medium">{row.topic}</span>
                  <span className="shrink-0 text-sm tabular-nums">
                    {changed ? (
                      <>
                        <s className="text-muted-foreground">
                          <span className="sr-only">was </span>
                          {minutes(row.before)}
                        </s>{" "}
                        <span className="font-semibold">
                          <span className="sr-only">now </span>
                          {minutes(row.after)}
                        </span>
                      </>
                    ) : (
                      <span className="text-muted-foreground">{minutes(row.after)}</span>
                    )}
                  </span>
                </div>
                <p className="text-sm text-muted-foreground">{row.reason}</p>
              </li>
            );
          })}
        </ul>
      </div>
      <figcaption className="text-sm text-muted-foreground">
        An example of how one diagnostic changes a day&apos;s plan. Not real student data.
      </figcaption>
    </figure>
  );
}
