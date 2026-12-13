import { useMemo, useState, type ReactNode } from "react";
import { useNavigate } from "react-router-dom";

export interface Column<T> {
  key: string;
  header: string;
  /** Short unit shown in the header, e.g. "USD" or "s". */
  unit?: string;
  align?: "left" | "right" | "center";
  sort?: (row: T) => number | string;
  render: (row: T) => ReactNode;
  className?: string;
  hideBelow?: "sm" | "md" | "lg";
}

interface Props<T> {
  caption: string;
  columns: Column<T>[];
  rows: T[];
  rowKey: (row: T) => string;
  rowHref?: (row: T) => string;
  initialSort?: { key: string; dir: "asc" | "desc" };
  empty?: ReactNode;
}

const hide = { sm: "hidden sm:table-cell", md: "hidden md:table-cell", lg: "hidden lg:table-cell" };

export function SortTable<T>({ caption, columns, rows, rowKey, rowHref, initialSort, empty }: Props<T>) {
  const [sort, setSort] = useState(initialSort);
  const navigate = useNavigate();

  const sorted = useMemo(() => {
    if (!sort) return rows;
    const col = columns.find((c) => c.key === sort.key);
    if (!col?.sort) return rows;
    const get = col.sort;
    return [...rows].sort((a, b) => {
      const x = get(a);
      const y = get(b);
      const r = x < y ? -1 : x > y ? 1 : 0;
      return sort.dir === "asc" ? r : -r;
    });
  }, [rows, sort, columns]);

  const toggle = (key: string) =>
    setSort((s) => (s?.key === key ? { key, dir: s.dir === "asc" ? "desc" : "asc" } : { key, dir: "desc" }));

  return (
    <div className="overflow-x-auto">
      <table className="w-full border-collapse text-left">
        <caption className="sr-only">{caption}</caption>
        <thead>
          <tr className="border-b border-line">
            {columns.map((c) => {
              const active = sort?.key === c.key;
              const align = c.align === "right" ? "text-right" : c.align === "center" ? "text-center" : "text-left";
              return (
                <th
                  key={c.key}
                  scope="col"
                  aria-sort={active ? (sort!.dir === "asc" ? "ascending" : "descending") : undefined}
                  className={`px-4 py-2.5 text-xs font-medium whitespace-nowrap text-ink-3 first:pl-4 sm:first:pl-6 last:pr-4 sm:last:pr-6 ${align} ${c.hideBelow ? hide[c.hideBelow] : ""}`}
                >
                  {c.sort ? (
                    <button
                      type="button"
                      onClick={() => toggle(c.key)}
                      className={`tap inline-flex items-center gap-1 rounded hover:text-ink ${active ? "text-ink" : ""}`}
                    >
                      {c.header}
                      {c.unit && <span className="font-normal text-ink-3">({c.unit})</span>}
                      <svg width="8" height="10" viewBox="0 0 8 10" aria-hidden className={active ? "opacity-100" : "opacity-40"}>
                        <path d="M4 1 1 4h6z" fill="currentColor" opacity={active && sort!.dir === "asc" ? 1 : 0.35} />
                        <path d="M4 9 1 6h6z" fill="currentColor" opacity={active && sort!.dir === "desc" ? 1 : 0.35} />
                      </svg>
                    </button>
                  ) : (
                    <>
                      {c.header}
                      {c.unit && <span className="font-normal"> ({c.unit})</span>}
                    </>
                  )}
                </th>
              );
            })}
          </tr>
        </thead>
        <tbody>
          {sorted.length === 0 ? (
            <tr>
              <td colSpan={columns.length}>{empty}</td>
            </tr>
          ) : (
            sorted.map((row) => {
              const href = rowHref?.(row);
              return (
                <tr
                  key={rowKey(row)}
                  onClick={href ? (e) => {
                    if ((e.target as HTMLElement).closest("a,button")) return;
                    navigate(href);
                  } : undefined}
                  className={`border-b border-line last:border-0 ${href ? "cursor-pointer hover:bg-sunken" : ""}`}
                >
                  {columns.map((c) => {
                    const align = c.align === "right" ? "text-right" : c.align === "center" ? "text-center" : "text-left";
                    return (
                      <td
                        key={c.key}
                        className={`px-4 py-3 align-top first:pl-4 sm:first:pl-6 last:pr-4 sm:last:pr-6 ${align} ${c.className ?? ""} ${c.hideBelow ? hide[c.hideBelow] : ""}`}
                      >
                        {c.render(row)}
                      </td>
                    );
                  })}
                </tr>
              );
            })
          )}
        </tbody>
      </table>
    </div>
  );
}
