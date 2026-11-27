import type { ReactNode } from "react";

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
        <div key={`t${i}`} className="my-3 overflow-x-auto">
          <table className="w-full min-w-[320px] text-sm">
            <thead>
              <tr>{head?.map((c, k) => <th key={k} className="border-b border-line py-1.5 pr-4 text-left text-muted">{inline(c)}</th>)}</tr>
            </thead>
            <tbody>
              {body.map((r, k) => (
                <tr key={k}>{r.map((c, j) => <td key={j} className="tabular border-b border-line/50 py-1.5 pr-4">{inline(c)}</td>)}</tr>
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
        <ul key={`u${i}`} className="my-2 list-disc space-y-1 pl-5 text-sm">
          {items.map((it, k) => <li key={k}>{inline(it)}</li>)}
        </ul>,
      );
      continue;
    }
    if (line.startsWith("> ")) {
      out.push(<blockquote key={i} className="my-3 rounded-xl border border-amber/30 bg-amber/10 p-3 text-sm text-amber">{inline(line.slice(2))}</blockquote>);
    } else if (line.startsWith("### ")) {
      out.push(<h4 key={i} className="mt-4 mb-1 font-semibold capitalize">{line.slice(4)}</h4>);
    } else if (line.startsWith("## ")) {
      out.push(<h3 key={i} className="mt-6 mb-2 text-lg font-semibold text-accent">{line.slice(3)}</h3>);
    } else if (line.startsWith("# ")) {
      out.push(<h2 key={i} className="mb-3 text-xl font-bold">{line.slice(2)}</h2>);
    } else if (line.trim()) {
      out.push(<p key={i} className="my-2 text-sm leading-relaxed">{inline(line)}</p>);
    }
    i++;
  }
  return <div>{out}</div>;
}
