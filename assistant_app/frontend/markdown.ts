/**
 * A tiny, safe markdown reader for the assistant's answers: paragraphs, **bold**, bullet and
 * numbered lists, headings (shown as bold lines) and pipe tables. It returns plain data;
 * components/Markdown.tsx turns it into React elements, so model text is never used as HTML.
 */

export type Inline = { text: string; bold: boolean };

export type Block =
  | { kind: "paragraph"; lines: Inline[][] }
  | { kind: "heading"; text: Inline[] }
  | { kind: "list"; ordered: boolean; items: Inline[][] }
  | { kind: "table"; header: Inline[][]; rows: Inline[][][] };

const LIST_ITEM = /^\s*(?:([-*•])|(\d+)[.)])\s+(.*)$/;
const TABLE_SEPARATOR = /^\s*\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)*\|?\s*$/;

/** Split "**bold** text" into parts. Unmatched ** stay as text. */
export function parseInline(text: string): Inline[] {
  const parts: Inline[] = [];
  const pattern = /\*\*(.+?)\*\*/g;
  let last = 0;
  for (const match of text.matchAll(pattern)) {
    const start = match.index ?? 0;
    if (start > last) parts.push({ text: text.slice(last, start), bold: false });
    parts.push({ text: match[1], bold: true });
    last = start + match[0].length;
  }
  if (last < text.length) parts.push({ text: text.slice(last), bold: false });
  return parts;
}

function cells(line: string): string[] {
  let row = line.trim();
  if (row.startsWith("|")) row = row.slice(1);
  if (row.endsWith("|")) row = row.slice(0, -1);
  return row.split("|").map((cell) => cell.trim());
}

function isTableLine(line: string): boolean {
  return line.trim().startsWith("|");
}

export function parseMarkdown(source: string): Block[] {
  const lines = source.replace(/\r\n?/g, "\n").split("\n");
  const blocks: Block[] = [];
  let i = 0;
  while (i < lines.length) {
    const line = lines[i];
    if (!line.trim()) {
      i += 1;
      continue;
    }

    if (isTableLine(line)) {
      const tableLines: string[] = [];
      while (i < lines.length && isTableLine(lines[i])) tableLines.push(lines[i++]);
      const hasHeader = tableLines.length > 1 && TABLE_SEPARATOR.test(tableLines[1]);
      const body = hasHeader ? tableLines.slice(2) : tableLines;
      blocks.push({
        kind: "table",
        header: hasHeader ? cells(tableLines[0]).map(parseInline) : [],
        rows: body
          .filter((row) => !TABLE_SEPARATOR.test(row))
          .map((row) => cells(row).map(parseInline)),
      });
      continue;
    }

    const heading = /^\s*#{1,6}\s+(.*)$/.exec(line);
    if (heading) {
      blocks.push({ kind: "heading", text: parseInline(heading[1].trim()) });
      i += 1;
      continue;
    }

    const first = LIST_ITEM.exec(line);
    if (first) {
      const ordered = Boolean(first[2]);
      const items: Inline[][] = [];
      let match: RegExpExecArray | null;
      while (
        i < lines.length &&
        (match = LIST_ITEM.exec(lines[i])) !== null &&
        Boolean(match[2]) === ordered
      ) {
        items.push(parseInline(match[3].trim()));
        i += 1;
      }
      blocks.push({ kind: "list", ordered, items });
      continue;
    }

    const paragraph: Inline[][] = [];
    while (
      i < lines.length &&
      lines[i].trim() &&
      !isTableLine(lines[i]) &&
      !LIST_ITEM.test(lines[i]) &&
      !/^\s*#{1,6}\s+/.test(lines[i])
    ) {
      paragraph.push(parseInline(lines[i].trim()));
      i += 1;
    }
    blocks.push({ kind: "paragraph", lines: paragraph });
  }
  return blocks;
}
