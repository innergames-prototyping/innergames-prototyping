import ReactMarkdown, { type Components } from 'react-markdown';
import { splitTables } from './markdownTables';

type MarkdownProps = { text: string };

/** Cells are short Markdown too: bold, code or a link. */
const INLINE: Components = { p: ({ children }) => <>{children}</> };

/**
 * Shows a Markdown file of a run, such as `results/rules.md` or D09. Raw HTML stays text and
 * images are left out: the files come from a model, and the page shows no outside content.
 */
export function Markdown({ text }: MarkdownProps) {
  return (
    <div className="markdown">
      {splitTables(text).map((part, index) =>
        part.kind === 'text' ? (
          <ReactMarkdown key={index} disallowedElements={['img']}>
            {part.text}
          </ReactMarkdown>
        ) : (
          <table key={index} className="table">
            <thead>
              <tr>
                {part.header.map((cell, column) => (
                  <th key={column} scope="col">
                    <ReactMarkdown components={INLINE} disallowedElements={['img']}>
                      {cell}
                    </ReactMarkdown>
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {part.rows.map((row, rowIndex) => (
                <tr key={rowIndex}>
                  {row.map((cell, column) => (
                    <td key={column}>
                      <ReactMarkdown components={INLINE} disallowedElements={['img']}>
                        {cell}
                      </ReactMarkdown>
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        ),
      )}
    </div>
  );
}
