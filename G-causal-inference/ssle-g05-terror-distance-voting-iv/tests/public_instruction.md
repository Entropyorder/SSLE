# Distance, voting, and identification with a historical instrument

## Research commission

Commission a focused causal-identification study: among districts that did not themselves experience a terrorist attack, how does the referendum Remain vote change with each additional 10 km from recently attacked districts? Use historical attack distance as a candidate instrument, assess its identification strength, and quantify effect sets, confidence sets, and boundaries at which conclusions change when the instrument retains a direct voting pathway. The target is the conditional linear distance response within observed support, holding backgrounds and the attack environment fixed, not the total policy effect of preventing attacks.

The note must state and justify its adjustment set and structural assumptions, estimate and report the relevant quantities, account for dependence and weak identification, and present the sensitivity analysis in original units. Present formulas, key tables and figures, and substantive interpretation in one coherent research note. Reconstructing event coordinates or individual interview windows is not required. Choose and justify your own scientifically defensible implementation and sensitivity scenarios; no particular sign, significance result, or numerical answer is prescribed.

## Inputs

The read-only research input is `/app/workspace/districts.csv`, an author-constructed aggregate exposure and voting table for 380 districts, with 14 columns and unique district key `lad`. It contains district observations, not upstream events or geometry. Do not alter input bytes.

- `remain`: Remain vote percentage. Report voting effects in percentage points.
- `dist_cent`: centroid distance in km to the nearest district attacked between January 2013 and June 23, 2016.
- `dist_hist7079`: centroid distance in km to the nearest district attacked in 1970–1979.
- `attack01`: recent own-attack indicator.
- `attack_cluster_cent`: nearest recently attacked district cluster key. Its numbers are categorical keys, not cardinal measurements.
- `attack_hist01`: own attack in 1996–2012.
- Seven 2001–2011 background changes: education (`quall4plus_sh_growth`), manufacturing (`ManufacturingShareGrowth`), migration from old EU members (`MigrantOldEUMemberGrowth`), migration from 2004/2007 accession countries (`MigrantEUAccessionGrowth`), other migrant origins (`MigrantElsewhereGrowth`), Muslim share (`muslim_sh_growth`), and older-population share (`pensionergrowth20012011`). Retain their recorded scales; regression standardization is permitted.

Observed within-cluster distance intervals define support; 10 km is the coefficient scale. Explain the timing and causal role of background adjustment, what conditional orthogonality and exclusion mean, and what a retained direct pathway does to identification. A continuous-distance slope is not automatically a binary-treatment complier effect.

## Final deliverables

Place the following in `/app/output/`:

1. **`distance_identification_note.docx`**: a self-contained scientific note covering the counterfactual, structural formulas, adjustment rationale, the estimates, weak-identification and finite-cluster evidence, effect-set and confidence-set figures under departures from exclusion, and conclusion-change boundaries in original units. Distinguish prespecified path-parameter ranges, population identified sets, plug-in sets, and confidence sets, faithfully retaining zero-crossing, empty, disconnected, and unbounded cases when they arise. Support substantive conclusions with the actual calculations and uncertainty.
2. **`analysis/`**: all necessary Python or R source and a dependency declaration, with one clearly documented entry point rebuilding every calculation and figure from the trusted input. Include the exact offline rebuild command and any required options in the note or source documentation. Candidate code must run from these delivered sources, without private solution or verifier paths. Source filenames and implementation are your choice.

No separate HTML, grid CSV, JSON effect summary, PDF, or backing database is required. Keep temporary calculations, figures used during rendering, caches, and logs outside the final deliverables; figures should be embedded in the note.

## Runtime and reproducibility

The target runtime is offline Linux with Python 3.12 and the scientific Python/DOCX stack (NumPy, pandas, SciPy, Matplotlib, python-docx and its lxml dependency), plus serif and mathematical fonts. R implementations are acceptable if their required runtime is available and declared. Do not download packages or data at execution time; declare dependencies and use the provisioned tools. Font substitution by an available equivalent serif/math family is presentation-only and must not alter scientific calculations. Treat `/app/workspace` as input and `/app/output` as final artifacts; use writable scratch outside output.

Your replay interface must accept the trusted workspace and a separate empty destination for rebuilt artifacts. An equivalent fully documented Python or R command is acceptable. The final evaluation checks artifact readability, independent reproducibility, mathematical/data consistency, and scientific quality, not conformity to a particular reference implementation.