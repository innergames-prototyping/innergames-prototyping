import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { expect, it, vi } from 'vitest';
import { describeError } from '../api/errorWords';
import { ApiError } from '../api/request';
import { ErrorState } from './ErrorState';

it('tells why, keeps the detail closed and can try again', async () => {
  const onRetry = vi.fn();
  const words = describeError(new ApiError(500, 'headline.json does not match'), {
    call: 'result',
  });
  render(<ErrorState words={words} onRetry={onRetry} />);

  expect(screen.getByRole('alert')).toHaveTextContent('This review could not be opened');
  expect(screen.getByText('500 headline.json does not match')).not.toBeVisible();

  await userEvent.click(screen.getByRole('button', { name: 'Try again' }));
  expect(onRetry).toHaveBeenCalledOnce();
});

it('lists the lines of the words, such as a reason per file', () => {
  render(<ErrorState words={{ title: 'Refused', text: 'Why:', items: ['a.bin: not a PDF'] }} />);

  expect(screen.getByRole('listitem')).toHaveTextContent('a.bin: not a PDF');
});
