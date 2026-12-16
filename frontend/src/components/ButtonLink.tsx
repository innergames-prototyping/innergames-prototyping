import { Link, type LinkProps } from 'react-router';
import { buttonClass, type ButtonLook } from './Button';

/** A link to another screen that looks like a button. */
export function ButtonLink({ variant, isSmall, className, ...props }: ButtonLook & LinkProps) {
  return <Link className={buttonClass({ variant, isSmall }, className)} {...props} />;
}
