import type { ReactNode } from 'react';

export type Column = {
  label: ReactNode;
  /** Numbers align to the right. */
  isNumber?: boolean;
};

type TableProps = {
  columns: Column[];
  /** The rows: `<tr>` elements, with `className="num"` on cells that hold numbers. */
  children: ReactNode;
  caption?: string;
};

/** A table of the base design: no lines except between the rows. */
export function Table({ columns, children, caption }: TableProps) {
  return (
    <table className="table">
      {caption === undefined ? null : <caption className="visually-hidden">{caption}</caption>}
      <thead>
        <tr>
          {columns.map((column, index) => (
            <th key={index} scope="col" className={column.isNumber ? 'num' : undefined}>
              {column.label}
            </th>
          ))}
        </tr>
      </thead>
      <tbody>{children}</tbody>
    </table>
  );
}
