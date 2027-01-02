# Transcribe the supplied historical pages

Read the supplied scans and produce a faithful, editable transcription. Preserve
original characters, page order, headings, printed annotations and reading order.
Do not translate, modernize or complete missing text from another edition.

## Input

Use the files in `/app/materials`. `scope.json` identifies the requested pages;
`CONVENTIONS.md` defines transcription, segment and index formats. The environment
is offline Linux with CPU tools. Use the image-reading tool to inspect the scans;
crop or enlarge regions as needed to read the original characters.

## Deliverables

Write these UTF-8 files:

- `/app/out/transcription.md`
- `/app/out/segments.jsonl`
- `/app/out/chapters.csv`

Follow the page anchors, heading policy and reading order in the supplied conventions.
Use one `〓` for each genuinely undecidable character. Keep the Markdown transcription,
structured segments and index consistent. No scripts, README or additional reports
are required.

You have 3600 seconds to complete this task.
