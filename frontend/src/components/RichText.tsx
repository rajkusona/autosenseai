import { Fragment } from "react";

const inline = (s: string) => s.split(/(\*\*[^*]+\*\*)/g).map((p, i) => p.startsWith("**") && p.endsWith("**") && p.length > 4 ? <strong key={i}>{p.slice(2, -2)}</strong> : <Fragment key={i}>{p}</Fragment>);

/** Minimal, XSS-safe markdown subset (paragraphs, bullets, **bold**) - no HTML injection. */
export function RichText({ text }: { text: string }) {
  const out: React.ReactNode[] = [];
  let list: string[] = [];
  const flush = () => { if (list.length) { out.push(<ul key={out.length} className="my-1 list-disc space-y-0.5 pl-5">{list.map((l, i) => <li key={i}>{inline(l)}</li>)}</ul>); list = []; } };
  text.split("\n").forEach((line) => {
    const m = /^\s*(?:[-*•]|\d+\.)\s+(.*)$/.exec(line);
    if (m) list.push(m[1]); else { flush(); if (line.trim()) out.push(<p key={out.length} className="my-1">{inline(line)}</p>); }
  });
  flush();
  return <>{out}</>;
}
