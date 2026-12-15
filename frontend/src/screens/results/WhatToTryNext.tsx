import { useId } from 'react';
import { describeError } from '../../api/errorWords';
import { isNotFound } from '../../api/request';
import { getDesignerQuestions } from '../../api/runs';
import type { DesignerQuestionsResult } from '../../api/types';
import { useLoad } from '../../api/useLoad';
import { ErrorState } from '../../components/ErrorState';
import { Steps } from '../../components/Steps';
import type { ResultsProps } from './resultsProps';

type Question = DesignerQuestionsResult['questions'][number];

/** "What to try next" in the side column: the ranked designer questions. Issue #66. */
export function WhatToTryNext({ run }: ResultsProps) {
  const titleId = useId();
  const questions = useLoad(getDesignerQuestions, run.id);
  return (
    <section className="card" aria-labelledby={titleId}>
      <h2 className="card-title" id={titleId}>
        What to try next
      </h2>
      {questions.status === 'loading' && (
        <div className="skeleton mt-3" role="status" aria-label="Loading the questions" />
      )}
      {questions.status === 'failed' && isNotFound(questions.error) && (
        <p className="muted mt-2">Not available for this run.</p>
      )}
      {questions.status === 'failed' && !isNotFound(questions.error) && (
        <div className="mt-3">
          <ErrorState
            words={describeError(questions.error, { call: 'result', run })}
            onRetry={questions.reload}
          />
        </div>
      )}
      {questions.status === 'ready' && <RankedQuestions questions={questions.data.questions} />}
    </section>
  );
}

function RankedQuestions({ questions }: { questions: Question[] }) {
  if (questions.length === 0) {
    return (
      <p className="muted mt-2">The simulation found no rules question that changes the result.</p>
    );
  }
  const ranked = questions.toSorted((first, second) => first.rank - second.rank);
  return (
    <>
      <Steps
        variant="ranked"
        steps={ranked.map((question) => ({
          label: (
            <>
              {question.question}
              <br />
              <span className="small muted">Measured: {question.measured_difference}</span>
            </>
          ),
        }))}
      />
      <p className="small muted mt-3">
        The rules questions that change the result most, from the simulation.
      </p>
    </>
  );
}
