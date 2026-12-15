import type { ButtonHTMLAttributes } from 'react';
import { classNames } from './classNames';

export type ButtonVariant = 'primary' | 'quiet' | 'yellow';

export type ButtonLook = {
  /** Without a variant the button has an outline. */
  variant?: ButtonVariant;
  isSmall?: boolean;
};

/** The class names of a button, for a button that is a link (`ButtonLink`) too. */
export function buttonClass({ variant, isSmall }: ButtonLook, className?: string): string {
  return classNames('btn', variant && `btn-${variant}`, isSmall && 'btn-small', className);
}

type ButtonProps = ButtonLook & ButtonHTMLAttributes<HTMLButtonElement>;

/** A button of the base design. It is never a submit button unless `type` says so. */
export function Button({ variant, isSmall, className, type = 'button', ...props }: ButtonProps) {
  return <button type={type} className={buttonClass({ variant, isSmall }, className)} {...props} />;
}
