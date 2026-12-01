---
name: book-<source>-to-<target>
description: >-
  <What it takes in> and produces <what it outputs>. Use when <the situations or
  phrasings that should trigger it>. Expects <prerequisite stage output, if any>.
---

# <Skill title>

<One or two sentences: what this stage does and where it sits in the pipeline.>

## Inputs

- `<path>`: <what it is and what state it must be in>

## Outputs

- `<path>`: <what it is and what "done" looks like>

## Dependencies

- `<tool>`: install with `<command>`

## Steps

1. Check that the inputs exist and conform to the
   [book HTML spec](../book-html-spec/SKILL.md). If not, stop and say which
   earlier stage to run.
2. <Step>
3. <Step>
4. Verify the output (<how>). Write any problems to `output/reports/<name>.md`.

## Edge cases

- <Case>: <how to handle it>

## References

- [`references/<file>.md`](references/<file>.md): read when <condition>.