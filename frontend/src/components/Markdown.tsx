import type { ReactNode } from "react";
import { Icon } from "./icons";

/**
 * Minimal, safe Markdown renderer for the report (headings, lists, tables, quotes,
 * bold). It builds React elements – never innerHTML – so no HTML injection is possible.
 */
function inline(text: string): ReactNode[] {
  const parts = text.split(/(\*\*[^*]+\*\*)/g);
  return parts.map((part, i) =>
    part.startsWith("**") && part.endsWith("**") ? <strong key={i}>{part.slice(2, -2)}</strong> : part,
  );
}

export function Markdown({ source }: { source: string }) {
  const lines = source.split("\n");
  const out: ReactNode[] = [];
  let i = 0;
  while (i < lines.length) {
    const line = lines[i] ?? "";
    if (line.startsWith("|")) {
      const rows: string[][] = [];
      while (i < lines.length && (lines[i] ?? "").startsWith("|")) {
        const cells = (lines[i] ?? "").split("|").slice(1, -1).map((c) => c.trim());
        if (!cells.every((c) => /^-+$/.test(c))) rows.push(cells);
        i++;
      }
      const [head, ...body] = rows;
      out.push(
        <div key={`t${i}`} className="my-4 overflow-x-auto">
          <table className="w-full min-w-[320px] text-sm">
            <thead>
              <tr>{head?.map((c, k) => <th key={k} scope="col" className="border-b border-line-strong py-2 pr-4 text-left text-xs font-medium text-muted">{inline(c)}</th>)}</tr>
            </thead>
            <tbody>
              {body.map((r, k) => (
                <tr key={k}>{r.map((c, j) => <td key={j} className="tabular border-b border-line py-2 pr-4">{inline(c)}</td>)}</tr>
              ))}
            </tbody>
          </table>
        </div>,
      );
      continue;
    }
    if (line.startsWith("- ")) {
      const items: string[] = [];
      while (i < lines.length && (lines[i] ?? "").startsWith("- ")) items.push((lines[i++] ?? "").slice(2));
      out.push(
        <ul key={`u${i}`} className="my-3 list-disc space-y-1.5 pl-5 text-sm leading-relaxed marker:text-muted">
          {items.map((it, k) => <li key={k}>{inline(it)}</li>)}
        </ul>,
      );
      continue;
    }
    if (line.startsWith("> ")) {
      out.push(
        <blockquote key={i} className="my-4 flex items-start gap-2.5 rounded-md bg-warn-container p-3 text-sm text-on-warn-container">
          <Icon name="warning" className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{inline(line.slice(2))}</span>
        </blockquote>,
      );
    } else if (line.startsWith("### ")) {
      out.push(<h4 key={i} className="mt-5 mb-1 text-sm font-semibold capitalize">{line.slice(4)}</h4>);
    } else if (line.startsWith("## ")) {
      out.push(<h3 key={i} className="text-title mt-8 mb-2 font-semibold">{line.slice(3)}</h3>);
    } else if (line.startsWith("# ")) {
      out.push(<h2 key={i} className="text-headline mb-4 font-semibold">{line.slice(2)}</h2>);
    } else if (line.trim()) {
      out.push(<p key={i} className="my-2 text-sm leading-relaxed">{inline(line)}</p>);
    }
    i++;
  }
  return <div className="report-prose">{out}</div>;
}
