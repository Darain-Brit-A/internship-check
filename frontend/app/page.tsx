"use client";

import { useEffect, useRef, useState } from "react";

type Lookup = { outcome: "found" | "not_found" | "unavailable" | "skipped"; detail: string };
type Result = {
  score: number;
  level: "high" | "caution" | "no_known_signs" | "not_enough_info";
  signs: { kind: string; title: string; evidence: string; points: number }[];
  lookups: Record<"company" | "domain" | "threats" | "classifier", Lookup>;
  next_steps: string[];
};

const LOOKUP_NAMES = {
  company: "Company register (MCA)",
  domain: "Website age",
  threats: "Google unsafe-site list",
  classifier: "Text model (experimental)",
};

function verdict({ level, signs }: Result) {
  if (level === "high") return "High risk: strong scam signs";
  if (level === "caution") return "Caution: some scam signs";
  if (level === "not_enough_info") return "Not enough information to judge";
  return signs.length ? "Only minor signs found" : "No known scam signs found";
}

function linkify(step: string) {
  return step.split(/(1930|https:\/\/cybercrime\.gov\.in)/).map((part, i) => {
    if (part === "1930") return <a key={i} href="tel:1930">1930</a>;
    if (part.startsWith("https://"))
      return <a key={i} href={part} target="_blank" rel="noreferrer">{part}</a>;
    return part;
  });
}

export default function Home() {
  const [text, setText] = useState("");
  const [company, setCompany] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState<Result | null>(null);
  const heading = useRef<HTMLHeadingElement>(null);

  useEffect(() => heading.current?.focus(), [result]);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setError("");
    setResult(null);
    if (!text.trim()) return setError("Paste the offer first.");
    setBusy(true);
    try {
      const response = await fetch("/api/check", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ text, company: company || null }),
      });
      const body = await response.json();
      if (!response.ok) throw new Error(body.detail);
      setResult(body);
    } catch (problem) {
      setError((problem instanceof Error && !(problem instanceof SyntaxError) && problem.message)
        || "Could not check right now. Try again in a minute.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <main>
      <header>
        <h1>Internship Check</h1>
        <p className="badge">Experimental</p>
        <p>
          Paste an internship mail, WhatsApp message or link to look for known scam signs. This tool can
          miss scams and can be wrong.
        </p>
      </header>

      <form onSubmit={submit}>
        <label htmlFor="offer">Offer message or link</label>
        <textarea id="offer" rows={9} maxLength={10000} required value={text}
          aria-describedby="privacy" onChange={(e) => setText(e.target.value)} />
        <label htmlFor="company">Company name (optional)</label>
        <input id="company" maxLength={200} value={company} onChange={(e) => setCompany(e.target.value)} />
        <p id="privacy" className="note">
          Your text is not stored. Links are never opened. Website names may be sent to a domain registry
          lookup, and links (without their query part) to Google Safe Browsing. Remove personal details first.
        </p>
        <button type="submit" disabled={busy}>{busy ? "Checking…" : "Check offer"}</button>
      </form>

      {error && <p role="alert" className="error">{error}</p>}

      {result && (
        <section aria-labelledby="verdict">
          <div className={`verdict ${result.level}`}>
            <h2 id="verdict" tabIndex={-1} ref={heading}>{verdict(result)}</h2>
            <p>{result.score} of 100 risk points. This is not a probability.</p>
          </div>

          {result.signs.length > 0 && (
            <>
              <h3>Why</h3>
              <ul className="signs">
                {result.signs.map((sign) => (
                  <li key={sign.kind}>
                    <strong>{sign.title}</strong> <span className="note">+{sign.points}</span>
                    <blockquote>{sign.evidence}</blockquote>
                  </li>
                ))}
              </ul>
            </>
          )}

          <h3>What to do now</h3>
          <ol>{result.next_steps.map((step) => <li key={step}>{linkify(step)}</li>)}</ol>

          <h3>Other checks</h3>
          <dl>
            {Object.entries(result.lookups).map(([key, lookup]) => (
              <div key={key}>
                <dt>{LOOKUP_NAMES[key as keyof typeof LOOKUP_NAMES]}</dt>
                <dd>
                  {(lookup.outcome === "unavailable" || lookup.outcome === "skipped") && (
                    <strong>Not checked. </strong>
                  )}
                  {lookup.detail}
                </dd>
              </div>
            ))}
          </dl>
          <p className="note">Finding no signs does not mean an offer is genuine.</p>
        </section>
      )}

      <footer>
        Lost money or shared an OTP? Call <a href="tel:1930">1930</a> or report at{" "}
        <a href="https://cybercrime.gov.in" target="_blank" rel="noreferrer">cybercrime.gov.in</a>.
      </footer>
    </main>
  );
}
