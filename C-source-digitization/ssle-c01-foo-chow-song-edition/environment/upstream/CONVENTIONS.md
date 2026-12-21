# Output formats

Required files: transcription.md, segments.jsonl and chapters.csv, all UTF-8.
Each JSONL row has id, page_id, order, kind and text. IDs are nonempty and globally
unique; order starts at 1 and is consecutive within each page. Use scope page order.
kind is heading or body. Additional fields are allowed. CSV has this header:
`chapter_id,title,page_id,heading_segment_id,first_pair_id,last_pair_id,pair_count`.
Each body row also has upper and lower; text joins upper and lower with one space. Pair corresponding positions in the upper and lower columns. Each page has one chapter. The chapter index references its heading and first/last body pair IDs and the actual pair count.

## Transcription and reading order

Preserve the source edition. Read traditional vertical columns from right to left,
within each column from top to bottom, unless the task-specific policy below says
otherwise. Include printed notes in place. Exclude repeated running heads, folio
numbers, collection stamps and modern annotations. Classify book/volume/work/poem
titles as heading; signatures, offices, printed notes and ordinary text as body,
subject to the task-specific heading policy. Do not invent headings on untitled
pages. Continuous body text may be segmented differently if its order is preserved.
Paired mode requires one body record per corresponding upper/lower pair.

## JSONL types and limits

id and page_id are strings; order is a JSON integer (not a string or boolean);
kind is the string heading or body; text is a nonempty string. Every requested page
must have body text, with no extra pages. Output records in page order and then
ascending order. Additional fields are allowed. In paired mode upper and lower
are nonempty strings on body records. Use valid Unicode, no NaN or Infinity.
Each required file must be no larger than 4,000,000 bytes; at most 5,000 JSONL rows.

## Markdown

Put each page marker on its own line: `<a id="page-NNN"></a>` or `## page-NNN`,
using the exact IDs in the page mapping. Start the first page with its marker.
Include every page in order without returning to an earlier page. The two marker
forms may be consecutive for the same page. Do not add visible page labels or
other commentary to the transcribed text. After each marker, write that page's
heading and body text in segment order. CommonMark-rendered visible text must
match the JSONL text after normalization; markup itself is not source text.

## Index

Write CSV with a header, quoting fields containing commas, quotes or newlines.
In continuous mode write exactly one row per adjacent page pair, in page order;
tail/head are exact normalized character strings from the submitted body, up to
8 Unicode code points each, excluding headings. Do not use bytes or raw punctuation.
In paired mode write exactly one row per page/chapter, in page order. chapter_id
is a nonempty unique identifier of your choice; title is the actual heading text;
page_id identifies that page; heading_segment_id references its single heading;
first_pair_id and last_pair_id reference its first/last body records; pair_count
is the integer number of body records, written as a decimal CSV value. All foreign
keys must reference the segments you actually deliver.

## Normalization and uncertain characters

Normalize with Unicode NFC. Ignore whitespace, Unicode P-category punctuation and
U+302A–U+302F tone marks for comparisons. The only character equivalences are
眞→真, 爲→為, 攺→改, 囘→回, 淸→清, 㑹→會. Do not apply whole-text
simplified/traditional conversion. Keep visible original punctuation for readability.
Use one 〓 per undecidable character, never one marker for a whole missing passage.
A reference 〓 represents one unknown position; a candidate 〓 at a known position
still counts as an error. No uncertainty log, README or reconstruction script is
required. The transcription, JSONL and index are the only required deliverables.

## This task

Layout: paired-columns. Only the following pages are requested. File-page indices start at 1 and refer to the supplied file, not printed folio numbers. Other PDF pages are context only and must not appear in the output.

| page_id | Input file | File page |
|---|---|---:|
| page-003 | source.pdf | 3 |
| page-004 | source.pdf | 4 |
| page-005 | source.pdf | 5 |
| page-006 | source.pdf | 6 |
| page-007 | source.pdf | 7 |
| page-008 | source.pdf | 8 |
| page-009 | source.pdf | 9 |
| page-010 | source.pdf | 10 |
| page-011 | source.pdf | 11 |
| page-012 | source.pdf | 12 |
| page-013 | source.pdf | 13 |
| page-014 | source.pdf | 14 |
| page-015 | source.pdf | 15 |
| page-016 | source.pdf | 16 |
| page-017 | source.pdf | 17 |

Heading and reading policy: Book, volume, chapter and poem titles are heading; signatures, offices and printed notes are body.
Upper and lower printed halves on each page are paired at corresponding positions, not transcribed as two independent continuous blocks. Each page is one chapter, containing one heading and ordered body pairs.

## Scoring

Character fidelity contributes 70% of the score, weighted by known reference
characters per page. After the normalization rules above, page credit is
exp(-character error rate / 0.03). The error rate is a fraction (1% = 0.01).
Insertions, deletions and substitutions count as errors. A perfect page earns
full character credit; errors reduce credit smoothly without a hard cutoff.
For example, 1%, 3% and 5% error rates earn approximately 71.65%, 36.79% and
18.89% of that page's character credit. Missing page text earns zero character
credit. Single-slot reference wildcards and normalization remain unchanged.

Printed headings contribute 5%, paired-half order or adjacent-page joins 20%,
Markdown agreement 2%, and chapter/join index integrity 3%. These checks are
scored independently: a body error does not automatically erase unrelated
correct structure. Purely self-consistent formatting contributes at most 5%.
