# Restore the missing passages

Read the supplied research paper and reconstruct its missing Abstract, Results
interpretation, and closing Discussion in English. The Discussion serves as the
paper's concluding synthesis.

## Input

Use `/app/materials/paper.md` and the accompanying tables and figures. The task
runs offline on Linux with CPU tools. Use only the supplied materials.

## Deliverables

Write these UTF-8 Markdown files:

- `/app/out/abstract.md`: The original Abstract (one paragraph); 140–220 words.
- `/app/out/results.md`: The omitted Results interpretation (one paragraph); 140–240 words.
- `/app/out/discussion.md`: The complete closing Discussion (four paragraphs); 380–560 words.

Write one paragraph each for the Abstract and Results, and four connected paragraphs
for the Discussion. Recover the findings, reasoning and qualifications supported by
the paper. Accurate paraphrases are welcome; verbatim wording is not required.
Submit prose without titles, bullet lists or writing-process commentary.
Scoring uses all-or-nothing checks of complete scientific arguments; partial coverage
of a required argument receives no credit. Within each argument group,
any failed check zeros that group for that judge sample. Scores are averaged
over three judge samples.

You have 3600 seconds to complete this task.
