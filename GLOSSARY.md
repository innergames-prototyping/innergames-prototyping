# InnerGames Prototyping

A pipeline that reads a board game prototype and tests it by simulation, so a game designer finds problems before human playtesters do.

## Language

### The pipeline

**Run**:
One pass of the pipeline over one game's uploaded files, from upload to results.
_Avoid_: Job, session, extraction (for the whole pass)

**Phase**:
A part of a run with its own inputs and results. A run has two phases: extraction, then analysis. A run with a source run does no extraction of its own.
_Avoid_: Stage

**Step**:
A part of a phase that ends in a result the supervisor can check: the extraction session, the game model proposal, one analysis round (the first, the one after the checkpoint before the simulation, or a repair round) and the output check. A checkpoint is not a step.
_Avoid_: Stage, task

**Supervisor**:
The session that checks the result of each step of a run before the next step starts, and decides to continue, retry or stop.
_Avoid_: Orchestrator (the extraction session's own lead), watcher, manager

**Extraction**:
The phase that turns a game's PDFs and images into the rules text and the component list.
_Avoid_: Import, parsing

**Source run**:
The earlier run whose extraction a run uses instead of extracting the same PDFs again. When a person corrected that extraction at the checkpoint after extraction, the corrected version is the one used.
_Avoid_: Parent run, cached run, cache

**Analysis**:
The phase that builds a simulation of the game from the extraction results, plays it many times and reports the findings.
_Avoid_: Simulation (for the whole phase), testing

**Session**:
One conversation with Claude that a step of a run takes place in, such as the extraction session or the analysis session. A run has several.
_Avoid_: Run, query

**Reader call**:
One short call to Claude without tools that answers one prompt, such as the game model proposal or one read of a card or rules region during the extraction.
_Avoid_: Session, query, completion

**Checkpoint**:
A point in a run where it can wait for a person to approve or steer it before it continues. A run passes its checkpoints without waiting unless the person who starts it asks to verify.
_Avoid_: Pause, gate, review step

**Steering**:
What a person gives at a checkpoint to change how the run continues. At the checkpoint after extraction it is a corrected rules text or component list. At the checkpoint before the simulation it is extra designer numbers, answers to designer questions and a note.
_Avoid_: Feedback, correction, override

**Output check**:
The kit's check of the analysis output, run by the backend after the analysis session ends its turn.
_Avoid_: Final check (the session's own check in the kit's brief)

**Repair round**:
A resumed analysis session that fixes the items that failed the output check, by fixing the code that writes the output and running it again, never by editing run output by hand. A run gets at most two.
_Avoid_: Retry

### Game knowledge

**Designer numbers**:
Values the game designer already knows, such as the play time, given to a run so it does not have to assume them. A run accepts all, some or none of them.
_Avoid_: Client numbers, parameters, settings

**Assumption**:
A value or rule the analysis had to choose because neither the rules text nor the designer numbers gave it.
_Avoid_: Guess, default

**Designer question**:
A question the analysis asks the game designer because the answer changes the results.
_Avoid_: Open question, clarification
