type TechnicalDetailProps = { detail: string };

/** What the backend said, closed by default, for the team when the designer sends it on. */
export function TechnicalDetail({ detail }: TechnicalDetailProps) {
  return (
    <details className="detail">
      <summary>Technical detail</summary>
      <pre>{detail}</pre>
    </details>
  );
}
