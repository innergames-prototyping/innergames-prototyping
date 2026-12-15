import { errorElementId, type FieldErrors } from './steering';

type FieldErrorWordsProps = { errors: FieldErrors; keys: string[] };

/** What is wrong with the fields of `keys`, under them. Each line is the description of its field. */
export function FieldErrorWords({ errors, keys }: FieldErrorWordsProps) {
  const wrong = keys.filter((key) => errors[key] !== undefined);
  if (wrong.length === 0) return null;
  return (
    <>
      {wrong.map((key) => (
        <p key={key} id={errorElementId(key)} className="small alert-text mt-1">
          {errors[key]}
        </p>
      ))}
    </>
  );
}
