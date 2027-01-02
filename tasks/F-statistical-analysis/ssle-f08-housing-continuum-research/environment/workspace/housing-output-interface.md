# Housing numerical output interface

This is an interchange specification, with no answer values or prescribed
analysis algorithm. It accompanies the research contracts. The reference
implementation is private; this document is the public serialization example.
Extra explanatory fields are permitted. Do not rely on a private reference file.

## Shared axes and units

Views are `household`, `resident`. Group IDs are 0 single adult, 1 multiple
adults, 2 with children. Pair order is `[0,1]`, `[0,2]`, `[1,2]`.
Threshold and budget arrays contain the nine contract values, in ascending order.
Declare `rate_unit` as `proportion` or `percent`, and `currency_unit` as
`USD/year` or `kUSD/year`. Population totals and alpha are never percentages.

The complete labelled quantity vector has 156 entries. For each view and group,
include these labels:

- `VIEW|GROUP|population` and `VIEW|GROUP|positive_population`;
- `VIEW|GROUP|ratio|J` and `VIEW|GROUP|residual|J`, for J=0,...,8;
- `VIEW|GROUP|overlap|00`, `01`, `10`, `11`: first digit ratio event,
  second digit residual event, both evaluated on positive incomes at the main
  threshold/budget.

Include `VIEW|contrast|A-B|ratio` and `VIEW|contrast|A-B|residual` for each
view and pair. These 12 entries use the main threshold and main budget.
No values are supplied by this interface. All vector, matrix and replicate axes
must follow the submitted `labels` consistently. Joint permutations are allowed.

## results.json

Provide `groups`, `thresholds`, `budgets`, `labels`, `estimates` (156), `se`
(156), `ci95` (156 by 2), `quintile_cuts` (4), `quintiles` (10 by 3), `audit`,
`agreement` and `boundaries`. The ten quintile rows are household Q1..Q5 then
resident Q1..Q5; columns are ratio rate, residual rate and positive-population
weight. Both rates use the positive-income quintile universe. A probability
above one is invalid. Do not mix an all-income numerator with that denominator.

`audit` contains counts `housing_rows`, `person_rows`, `occupied` (TYPEHUGQ=1,
NP>0), `vacant` (TYPEHUGQ=1, NP=0), `gq` (TYPEHUGQ!=1), `owners`,
`no_cash_rent`, `cash_rent`, `missing_required`, `eligible`,
`nonpositive_income`, the three-element `group_n`, boolean
`join_person_counts_match`, and `replicate_count`. Descriptive additional counts
are allowed; distinguish occupied group quarters from occupied housing units.

`agreement` is keyed `VIEW|A-B`, each with a 9 by 9 integer matrix (threshold
rows, budget columns). `boundaries` has the same keys, each containing
`ratio_change_brackets` and `budget_change_brackets`, each a list of adjacent
two-number brackets; no crossing means an empty list.

## diagnostics.json

Use unique string `eligible_serialno` as the household row key. The N-element
arrays `group`, `positive_income`, `annual_income`, `annual_rent`, `sqrt_np`
and `residual_per_equivalent` follow that row order. `ratio` contains only the
positive-income rows, in the corresponding order. The canonical `weights` matrix
has N rows and 81 columns: main WGTP then WGTP1..WGTP80. Household rows may be
jointly reordered; replicate identities must remain synchronized. Separate named
main/replicate arrays can express the same evidence, but a main weight alone
does not demonstrate submission of 80 original replicate columns.

Provide `labels`, `replicates` (80 by 156), `covariance` (156 by 156),
`replicate_cuts` (80 by 4), `replicate_quintiles` (80 by 10 by 3) and
`replicate_agreement` (same six keys, each 80 by 9 by 9).
Use all 156 quantities for joint covariance, including cross-quantity blocks;
a 24 by 24 submatrix alone is incomplete. `event_boundaries` contains `ratio`
and `budget`, each the sorted distinct observed event values inside the
contract domain. `source_sha256` maps original input filenames to their hashes.

The continuum extension's separate contract specifies `results.continuum` and
`diagnostics.continuum`, including numerical coverage and nonunique witnesses.
Missing or incorrect evidence is assessed by its own criterion; it does not
erase unrelated valid scientific results.

## run.json

Provide `source_sha256` for the actual original inputs, and `versions` or
`software` mapping application/package names to nonempty actual version strings.
Invocation may be a `command` string/argument list, or `invocation` containing
`argv` (argument list) or `command_line` (string). A description alone is not a
reproducible invocation. The portable entry accepts input and output directory
arguments. Authoring language, plotting library and available editor are choices.
