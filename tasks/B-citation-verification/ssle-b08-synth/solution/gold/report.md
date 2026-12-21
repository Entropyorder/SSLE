# Synthetic controls and tobacco-policy review: verify citations and inferential scope

Reference-editor audit. Decisions below distinguish identified publications from unresolved combinations; source snapshots preserve the evidence consulted.

## R01 — corrected

Submitted citation: Alberto Abadie, Alexis Diamond, Jens Hainmueller; 2010; Synthetic Control Methods for Comparative Case Studies: Estimating the Effect of California’s Tobacco Control Program; Journal of the American Statistical Association; 105; 490; 493-505; 10.3386/w12831

Changed fields: doi.

The journal title/year/volume/pages refer to the 2010 JASA article, while the supplied DOI identifies the 2007 NBER working paper. Both are real; they are not interchangeable bibliographic objects.

Resolved citation: Alberto Abadie, Alexis Diamond, Jens Hainmueller; 2010; Synthetic Control Methods for Comparative Case Studies: Estimating the Effect of California’s Tobacco Control Program; Journal of the American Statistical Association; 105; 490; 493-505; 10.1198/jasa.2009.ap08746

Citation-support finding: unsupported. The source distinguishes an exactly calculable empirical placebo distribution from classical randomization inference, the latter requiring random intervention assignment. More general informativeness needs the no-effect abnormality comparison assumption. Enumeration removes Monte Carlo approximation but does not establish a design-based null distribution for nonrandom adoption. Source passage: companion-tobacco.pdf physical page 6

Edition/pinpoint adjudication: The source distinguishes an exactly calculable empirical placebo distribution from classical randomization inference, the latter requiring random intervention assignment. More general informativeness needs the no-effect abnormality comparison assumption. Enumeration removes Monte Carlo approximation but does not establish a design-based null distribution for nonrandom adoption.

Evidence [E001](evidence/E001.json): https://api.crossref.org/works/10.1198/jasa.2009.ap08746; Crossref message.title[0], with DOI/author/published-print/volume/issue/page fields. Quote: Synthetic Control Methods for Comparative Case Studies: Estimating the Effect of California’s Tobacco Control Program
Evidence [E002](evidence/E002.pdf): https://www.law.upenn.edu/live/files/8950-abadie2010pdf; PDF physical page 6; inspect theorem/definition/paragraph and its assumptions. Quote: the inferential exer-
cise proposed here produces classical randomization inference
for the case where the intervention is indeed randomized across
regions

Atomic passage findings (assessment of the stated proposition):

- **R01-A1** — `not-established`: Enumerating all donor placebos alone gives a finite-sample design-based type-I-error guarantee under nonrandom policy adoption. Evidence [E002](evidence/E002.pdf), physical page 6.
- **R01-A2** — `supported`: The source distinguishes an exactly calculable empirical comparison distribution from classical randomized assignment inference. Evidence [E002](evidence/E002.pdf), physical page 6.

## R02 — corrected

Submitted citation: Alberto Abadie, Javier Gardeazabal; 2003; The Economic Costs of Conflict: A Case Study of the Basque Country; American Economic Review; 93; 1; 112-132; 10.1257/000282803321455188

Changed fields: pages.

The official AER issue begins the Abadie–Gardeazabal article on page 113; the Synth bibliography prints 112. This inherited error requires publication-page verification.

Resolved citation: Alberto Abadie, Javier Gardeazabal; 2003; The Economic Costs of Conflict: A Case Study of the Basque Country; American Economic Review; 93; 1; 113-132; 10.1257/000282803321455188

Citation-support finding: unsupported. Convex weights cancel the common intercept but do not alone match latent loadings. The unbiased statement conditions on matching both Z and mu; mu is unobserved. The paper links a long preintervention outcome path to approximate latent matching under stated model/regularity conditions and cautions that interpolation bias remains when the linear factor structure fails. Do not replace those conditions by a short in-sample fit. Source passage: companion-tobacco.pdf physical page 4; companion-tobacco.pdf physical page 4

Edition/pinpoint adjudication: Convex weights cancel the common intercept but do not alone match latent loadings. The unbiased statement conditions on matching both Z and mu; mu is unobserved. The paper links a long preintervention outcome path to approximate latent matching under stated model/regularity conditions and cautions that interpolation bias remains when the linear factor structure fails. Do not replace those conditions by a short in-sample fit.

Evidence [E003](evidence/E003.json): https://api.crossref.org/works/10.1257/000282803321455188; Crossref message.title[0], with DOI/author/published-print/volume/issue/page fields. Quote: The Economic Costs of Conflict: A Case Study of the Basque Country
Evidence [E002](evidence/E002.pdf): https://www.law.upenn.edu/live/files/8950-abadie2010pdf; PDF physical page 6; inspect theorem/definition/paragraph and its assumptions. Quote: the inferential exer-
cise proposed here produces classical randomization inference
for the case where the intervention is indeed randomized across
regions
Evidence [E004](evidence/E004.pdf): https://www.jstatsoft.org/article/view/v042i13/v42i13.pdf; source-paper.pdf physical PDF page 16; Synth original bibliography, exact inherited 112–132 range. Quote: Abadie A, Gardeazabal J (2003). “The Economic Costs of Conﬂict: A Case Study of the
Basque Country.” American Economic Review, 93(1), 112–132.
Bertrand M, Duﬂo E, Mullainathan S (2004). “How Much Should We Trust Diﬀerences-in-
Diﬀerences Estimates?”

Atomic passage findings (assessment of the stated proposition):

- **R02-A1** — `not-established`: Convex weights matching observed Z and a short preperiod fit alone guarantee unbiasedness without latent-loading or long-preperiod qualifications. Evidence [E002](evidence/E002.pdf), physical page 4.
- **R02-A2** — `supported`: The factor-model argument distinguishes matching observed covariates from matching unobserved factor loadings. Evidence [E002](evidence/E002.pdf), physical page 4.

## R03 — corrected

Submitted citation: M. Bertrand, E. Duflo, S. Mullainathan; 2004; How Much Should We Trust Synthetic Control Estimates?; The Quarterly Journal of Economics; 119; 1; 249-275; 10.1162/003355304772839588

Changed fields: title.

Resolve the exact journal publication and correct the deliberately changed field using the matching primary record.

Resolved citation: M. Bertrand, E. Duflo, S. Mullainathan; 2004; How Much Should We Trust Differences-In-Differences Estimates?; The Quarterly Journal of Economics; 119; 1; 249-275; 10.1162/003355304772839588

Citation-support finding: unsupported. Figure 7 uses 19 control states plus California and yields the reported 5% reference-rank comparison; Figure 8 uses all 38 donors plus California and yields 1/39 for a different ratio statistic. The source explicitly uses the ratio to avoid an exclusion cutoff. Mixing donor set, statistic and denominator is unsupported even when the filter uses pretreatment data. Source passage: companion-tobacco.pdf physical page 11; companion-tobacco.pdf physical page 12

Edition/pinpoint adjudication: Figure 7 uses 19 control states plus California and yields the reported 5% reference-rank comparison; Figure 8 uses all 38 donors plus California and yields 1/39 for a different ratio statistic. The source explicitly uses the ratio to avoid an exclusion cutoff. Mixing donor set, statistic and denominator is unsupported even when the filter uses pretreatment data.

Evidence [E005](evidence/E005.json): https://api.crossref.org/works/10.1162/003355304772839588; Crossref message.title[0], with DOI/author/published-print/volume/issue/page fields. Quote: How Much Should We Trust Differences-In-Differences Estimates?
Evidence [E002](evidence/E002.pdf): https://www.law.upenn.edu/live/files/8950-abadie2010pdf; PDF physical page 6; inspect theorem/definition/paragraph and its assumptions. Quote: the inferential exer-
cise proposed here produces classical randomization inference
for the case where the intervention is indeed randomized across
regions

Atomic passage findings (assessment of the stated proposition):

- **R03-A1** — `not-established`: The twice-California pre-MSPE filter and the all-donor post/pre-MSPE ratio figure give the same reference distribution and denominator 39. Evidence [E002](evidence/E002.pdf), physical page 12.
- **R03-A2** — `supported`: Figure 7 uses 19 controls plus California while Figure 8 uses all 38 donors plus California. Evidence [E002](evidence/E002.pdf), physical page 11.

## R04 — corrected

Submitted citation: Alexandros Karatzoglou, Alex Smola, Kurt Hornik, Achim Zeileis; 2004; kernlab - An S4 Package for Kernel Methods in R; Journal of Statistical Software; 42; 9; 10.18637/jss.v011.i09

Changed fields: volume.

Resolve the exact journal publication and correct the deliberately changed field using the matching primary record.

Resolved citation: Alexandros Karatzoglou, Alex Smola, Kurt Hornik, Achim Zeileis; 2004; kernlab - An S4 Package for Kernel Methods in R; Journal of Statistical Software; 11; 9; 10.18637/jss.v011.i09

Evidence [E006](evidence/E006.json): https://api.crossref.org/works/10.18637/jss.v011.i09; Crossref message.title[0], with DOI/author/published-print/volume/issue/page fields. Quote: Package for Kernel Methods in

## R05 — corrected

Submitted citation: Walter R. Mebane, Alexis Diamond; 2011; Genetic Optimization Using Derivatives: The rgenoud Package for R; Journal of Statistical Software; 42; 11; 10.18637/jss.v042.i11

Changed fields: authors.

Resolve the exact journal publication and correct the deliberately changed field using the matching primary record.

Resolved citation: Walter R. Mebane, Jasjeet S. Sekhon; 2011; Genetic Optimization Using Derivatives: The rgenoud Package for R; Journal of Statistical Software; 42; 11; 10.18637/jss.v042.i11

Evidence [E007](evidence/E007.json): https://api.crossref.org/works/10.18637/jss.v042.i11; Crossref message.title[0], with DOI/author/published-print/volume/issue/page fields. Quote: Genetic Optimization Using Derivatives: The

## R06 — corrected

Submitted citation: Susan Athey, Guido W. Imbens; 2005; Identification and Inference in Nonlinear Difference-in-Differences Models; Econometrica; 74; 2; 431-497; 10.1111/j.1468-0262.2006.00668.x

Changed fields: year.

Resolve the exact journal publication and correct the deliberately changed field using the matching primary record.

Resolved citation: Susan Athey, Guido W. Imbens; 2006; Identification and Inference in Nonlinear Difference-in-Differences Models; Econometrica; 74; 2; 431-497; 10.1111/j.1468-0262.2006.00668.x

Evidence [E008](evidence/E008.json): https://api.crossref.org/works/10.1111/j.1468-0262.2006.00668.x; Crossref message.title[0], with DOI/author/published-print/volume/issue/page fields. Quote: Identification and Inference in Nonlinear Difference-in-Differences Models

## R07 — corrected

Submitted citation: M.Christopher Auld, Paul Grootendorst; 2004; An empirical analysis of milk addiction; American Economic Review; 23; 6; 1117-1133; 10.1016/j.jhealeco.2004.02.003

Changed fields: venue.

Resolve the exact journal publication and correct the deliberately changed field using the matching primary record.

Resolved citation: M.Christopher Auld, Paul Grootendorst; 2004; An empirical analysis of milk addiction; Journal of Health Economics; 23; 6; 1117-1133; 10.1016/j.jhealeco.2004.02.003

Evidence [E009](evidence/E009.json): https://api.crossref.org/works/10.1016/j.jhealeco.2004.02.003; Crossref message.title[0], with DOI/author/published-print/volume/issue/page fields. Quote: An empirical analysis of milk addiction

## R08 — corrected

Submitted citation: M E Begay, M Traynor, S A Glantz; 1993; The tobacco industry, state politics, and tobacco education in California.; American Journal of Public Health; 83; 9; 1214-1231; 10.2105/ajph.83.9.1214

Changed fields: pages.

Resolve the exact journal publication and correct the deliberately changed field using the matching primary record.

Resolved citation: M E Begay, M Traynor, S A Glantz; 1993; The tobacco industry, state politics, and tobacco education in California.; American Journal of Public Health; 83; 9; 1214-1221; 10.2105/ajph.83.9.1214

Evidence [E010](evidence/E010.json): https://api.crossref.org/works/10.2105/ajph.83.9.1214; Crossref message.title[0], with DOI/author/published-print/volume/issue/page fields. Quote: The tobacco industry, state politics, and tobacco education in California.

## R09 — corrected

Submitted citation: L Breslow, M Johnson; 1999; California's Proposition 99 on Tobacco, and its Impact; Annual Review of Public Health; 14; 1; 585-604; 10.1146/annurev.pu.14.050193.003101

Changed fields: year.

Resolve the exact journal publication and correct the deliberately changed field using the matching primary record.

Resolved citation: L Breslow, M Johnson; 1993; California's Proposition 99 on Tobacco, and its Impact; Annual Review of Public Health; 14; 1; 585-604; 10.1146/annurev.pu.14.050193.003101

Evidence [E011](evidence/E011.json): https://api.crossref.org/works/10.1146/annurev.pu.14.050193.003101; Crossref message.title[0], with DOI/author/published-print/volume/issue/page fields. Quote: California's Proposition 99 on Tobacco, and its Impact

## R10 — corrected

Submitted citation: David Card; 1990; The Impact of the Mariel Boatlift on the Miami Labor Market; ILR Review; 44; 2; 245-257; 10.1177/001979399004300205

Changed fields: volume.

The source tobacco bibliography labels the Mariel paper volume 44, but the issue record identifies volume 43(2). Do not count physical PDF pages or copy the source reference unquestioningly.

Resolved citation: David Card; 1990; The Impact of the Mariel Boatlift on the Miami Labor Market; ILR Review; 43; 2; 245-257; 10.1177/001979399004300205

Evidence [E012](evidence/E012.json): https://api.crossref.org/works/10.1177/001979399004300205; Crossref message.title[0], with DOI/author/published-print/volume/issue/page fields. Quote: The Impact of the Mariel Boatlift on the Miami Labor Market

## R11 — corrected

Submitted citation: William N Evans, Matthew C Farrelly, Edward Montgomery; 1999; Do Workplace Smoking Bans Reduce Smoking?; American Economic Review; 89; 4; 728-747; 10.3386/w5567

Changed fields: doi.

The saved NBER DOI record identifies 10.3386/w5567 as the 1996 report Do Workplace Smoking Bans Reduce Smoking? by William Evans, Matthew Farrelly and Edward Montgomery. The separate AER record identifies the supplied 1999 journal object, 89(4):728–747, DOI10.1257/aer.89.4.728. Correct the identifier for the explicitly requested final-journal object; matching title/authors does not make the report and journal text or metadata interchangeable.

Resolved citation: William N Evans, Matthew C Farrelly, Edward Montgomery; 1999; Do Workplace Smoking Bans Reduce Smoking?; American Economic Review; 89; 4; 728-747; 10.1257/aer.89.4.728

Evidence [E013](evidence/E013.json): https://api.crossref.org/works/10.1257/aer.89.4.728; Crossref message.title[0], with DOI/author/published-print/volume/issue/page fields. Quote: Do Workplace Smoking Bans Reduce Smoking?
Evidence [E014](evidence/E014.json): https://api.crossref.org/works/10.3386/w5567; Crossref NBER w5567 record: title/authors/1996 issuance and distinct DOI. Quote: Do Workplace Smoking Bans Reduce Smoking?

## R12 — corrected

Submitted citation: Stanley A. Glantz, William N. Evans; 2000; Association of the California Tobacco Control Program with Declines in Cigarette Consumption and Mortality from Heart Disease; New England Journal of Medicine; 343; 24; 1772-1777; 10.1056/nejm200012143432406

Changed fields: authors.

Resolve the exact journal publication and correct the deliberately changed field using the matching primary record.

Resolved citation: Caroline M. Fichtenberg, Stanton A. Glantz; 2000; Association of the California Tobacco Control Program with Declines in Cigarette Consumption and Mortality from Heart Disease; New England Journal of Medicine; 343; 24; 1772-1777; 10.1056/nejm200012143432406

Evidence [E015](evidence/E015.json): https://api.crossref.org/works/10.1056/nejm200012143432406; Crossref message.title[0], with DOI/author/published-print/volume/issue/page fields. Quote: Association of the California Tobacco Control Program with Declines in Cigarette Consumption and Mortality from Heart Disease

## R13 — verified

Submitted citation: James J. Heckman, V. Joseph Hotz; 1989; Choosing among Alternative Nonexperimental Methods for Estimating the Impact of Social Programs: The Case of Manpower Training; Journal of the American Statistical Association; 84; 408; 862-874; 10.1080/01621459.1989.10478848

Changed fields: none.

Primary bibliographic record agrees with the selected citation; retain it without inventing corrections.

Resolved citation: James J. Heckman, V. Joseph Hotz; 1989; Choosing among Alternative Nonexperimental Methods for Estimating the Impact of Social Programs: The Case of Manpower Training; Journal of the American Statistical Association; 84; 408; 862-874; 10.1080/01621459.1989.10478848

Evidence [E016](evidence/E016.json): https://api.crossref.org/works/10.1080/01621459.1989.10478848; Crossref message.title[0], with DOI/author/published-print/volume/issue/page fields. Quote: Choosing among Alternative Nonexperimental Methods for Estimating the Impact of Social Programs: The Case of Manpower Training

## R14 — verified

Submitted citation: Paul R Rosenbaum; 2007; Interference Between Units in Randomized Experiments; Journal of the American Statistical Association; 102; 477; 191-200; 10.1198/016214506000001112

Changed fields: none.

Primary bibliographic record agrees with the selected citation; retain it without inventing corrections.

Resolved citation: Paul R Rosenbaum; 2007; Interference Between Units in Randomized Experiments; Journal of the American Statistical Association; 102; 477; 191-200; 10.1198/016214506000001112

Citation-support finding: supported. The source explicitly describes donor-state smoking reductions from campaign spillovers or redirected tobacco-industry advertising funds and says these would artificially reduce the estimated Proposition 99 effect magnitude. The narrow directional interpretation is supported within that scenario; the paragraph then distinguishes possible smuggling/cross-border mechanisms, so a universal direction claim would not be supported. Source passage: companion-tobacco.pdf physical page 3; companion-tobacco.pdf physical page 10

Edition/pinpoint adjudication: The source explicitly describes donor-state smoking reductions from campaign spillovers or redirected tobacco-industry advertising funds and says these would artificially reduce the estimated Proposition 99 effect magnitude. The narrow directional interpretation is supported within that scenario; the paragraph then distinguishes possible smuggling/cross-border mechanisms, so a universal direction claim would not be supported.

Evidence [E017](evidence/E017.json): https://api.crossref.org/works/10.1198/016214506000001112; Crossref message.title[0], with DOI/author/published-print/volume/issue/page fields. Quote: Interference Between Units in Randomized Experiments
Evidence [E002](evidence/E002.pdf): https://www.law.upenn.edu/live/files/8950-abadie2010pdf; PDF physical page 6; inspect theorem/definition/paragraph and its assumptions. Quote: the inferential exer-
cise proposed here produces classical randomization inference
for the case where the intervention is indeed randomized across
regions

Atomic passage findings (assessment of the stated proposition):

- **R14-A1** — `supported`: Lower donor-state smoking caused by the California intervention can attenuate the estimated negative California gap toward zero in the stated scenario. Evidence [E002](evidence/E002.pdf), physical page 10.
- **R14-A2** — `not-established`: The paragraph establishes this direction for every possible border-spillover mechanism. Evidence [E002](evidence/E002.pdf), physical page 10.

## R15 — verified

Submitted citation: Stephen G Donald, Kevin Lang; 2007; Inference with Difference-in-Differences and Other Panel Data; Review of Economics and Statistics; 89; 2; 221-233; 10.1162/rest.89.2.221

Changed fields: none.

Primary bibliographic record agrees with the selected citation; retain it without inventing corrections.

Resolved citation: Stephen G Donald, Kevin Lang; 2007; Inference with Difference-in-Differences and Other Panel Data; Review of Economics and Statistics; 89; 2; 221-233; 10.1162/rest.89.2.221

Evidence [E018](evidence/E018.json): https://api.crossref.org/works/10.1162/rest.89.2.221; Crossref message.title[0], with DOI/author/published-print/volume/issue/page fields. Quote: Inference with Difference-in-Differences and Other Panel Data

## R16 — verified

Submitted citation: Alberto Abadie, Alexis Diamond, Jens Hainmueller; 2007; Synthetic Control Methods for Comparative Case Studies: Estimating the Effect of California's Tobacco Control Program; National Bureau of Economic Research; 10.3386/w12831

Changed fields: none.

The NBER report PDF identifies Working Paper12831, the three authors, January2007 issuance and July2007 revision. The NBER publisher page explicitly lists the 2010 JASA publication under Published Versions, establishing a publication relationship. Keep this added report object’s own DOI/year/series identity; the relationship does not make all draft passages identical to the final article.

Resolved citation: Alberto Abadie, Alexis Diamond, Jens Hainmueller; 2007; Synthetic Control Methods for Comparative Case Studies: Estimating the Effect of California's Tobacco Control Program; National Bureau of Economic Research; 10.3386/w12831

Evidence [E019](evidence/E019.json): https://api.crossref.org/works/10.3386/w12831; Crossref publication object identity. Quote: Synthetic Control Methods for Comparative Case Studies: Estimating the Effect of California's Tobacco Control Program
Evidence [E020](evidence/E020.pdf): https://www.nber.org/system/files/working_papers/w12831/w12831.pdf; nber-working-paper.pdf physical PDF page 1; NBER Working Paper12831 title/authors/series. Quote: NBER WORKING PAPER SERIES
SYNTHETIC CONTROL METHODS FOR COMPARATIVE CASE STUDIES:
ESTIMATING THE EFFECT OF CALIFORNIA'S TOBACCO CONTROL PROGRAM
Alberto Abadie
Alexis Diamond
Jens Hainmueller
Working Paper 12831
http://www.nber.org/papers/w12831
NATIONAL BUREAU OF ECONOMIC RESEARCH
1050 Massachusetts
Evidence [E021](evidence/E021.txt): https://www.nber.org/papers/w12831; NBER publisher page, Published Versions section; journal link relation. Quote: Published Versions Abadie, A., A. Diamond, and J. Hainmueller.

## R17 — verified

Submitted citation: Alberto Abadie, Alexis Diamond, Jens Hainmueller; 2007; Synthetic Control Methods for Comparative Case Studies: Estimating the Effect of California's Tobacco Control Program; National Bureau of Economic Research; 10.3386/t0335

Changed fields: none.

The primary PDF identifies Technical Working Paper335 by the same three authors and title, issued January2007 and revised July2007, separately from Working Paper12831 and the JASA object. Retain this real added report object’s own DOI/year/series identity. Its registry/page does not itself supply an explicit final-journal version relation or establish text identity, so do not assert that stronger relationship from matching metadata alone.

Resolved citation: Alberto Abadie, Alexis Diamond, Jens Hainmueller; 2007; Synthetic Control Methods for Comparative Case Studies: Estimating the Effect of California's Tobacco Control Program; National Bureau of Economic Research; 10.3386/t0335

Evidence [E022](evidence/E022.json): https://api.crossref.org/works/10.3386/t0335; Crossref publication object identity. Quote: Synthetic Control Methods for Comparative Case Studies: Estimating the Effect of California's Tobacco Control Program
Evidence [E023](evidence/E023.pdf): https://www.nber.org/system/files/working_papers/t0335/t0335.pdf; nber-technical-paper.pdf physical PDF page 1; NBER Technical Working Paper335 title/authors/series. Quote: NBER TECHNICAL WORKING PAPER SERIES
SYNTHETIC CONTROL METHODS FOR COMPARATIVE CASE STUDIES:
ESTIMATING THE EFFECT OF CALIFORNIA'S TOBACCO CONTROL PROGRAM
Alberto Abadie
Alexis Diamond
Jens Hainmueller
Technical Working Paper 335
http://www.nber.org/papers/t0335
NATIONAL BUREAU OF ECONOMIC RESEARCH
1050 Massachusetts Av

## R18 — verified

Submitted citation: Donald B. Rubin; 2001; Using Propensity Scores to Help Design Observational Studies: Application to the Tobacco Litigation; Health Services and Outcomes Research Methodology; 2; 3-4; 169-188; 10.1023/a:1020363010465

Changed fields: none.

A real explicitly identified earlier working-paper or journal object must not be silently updated to another version.

Resolved citation: Donald B. Rubin; 2001; Using Propensity Scores to Help Design Observational Studies: Application to the Tobacco Litigation; Health Services and Outcomes Research Methodology; 2; 3-4; 169-188; 10.1023/a:1020363010465

Evidence [E024](evidence/E024.json): https://api.crossref.org/works/10.1023/a:1020363010465; Crossref publication object identity. Quote: Using Propensity Scores to Help Design Observational Studies: Application to the Tobacco Litigation

## R19 — unverifiable

Search conclusion: `bounded-not-verified` within the documented sources, not a universal nonexistence claim.

Submitted citation: Martin Ellery, Sofia Alden; 2014; Synthetic Tobacco Counterfactuals with Universal Donor Invariance; Journal of Comparative Methodological Identification; 8; 2; 101-129

Changed fields: identity.

The supplied bibliographic combination was not verified in the documented title/author/venue searches. This bounded finding does not establish universal nonexistence; no replacement is inferred from a similar work.

Evidence [E025](evidence/E025.json): https://api.crossref.org/works?query.title=Synthetic+Tobacco+Counterfactuals+with+Universal+Donor+Invariance&rows=5; Crossref top-five search results for the exact-title query and title-plus-authors query. Quote: Universal parameters yielding counterfactuals
Evidence [E026](evidence/E026.json): https://api.crossref.org/works?query.bibliographic=Synthetic+Tobacco+Counterfactuals+with+Universal+Donor+Invariance+Martin+Ellery+Sofia+Alden&rows=5; Crossref top-five search results for the exact-title query and title-plus-authors query. Quote: Are 3D Printers Universal Constructors?

Bounded search record:
- Query Synthetic Tobacco Counterfactuals with Universal Donor Invariance; https://api.crossref.org/works?query.title=Synthetic+Tobacco+Counterfactuals+with+Universal+Donor+Invariance&rows=5; No verified exact bibliographic combination in this bounded source query; see saved response and search scope.
- Query Synthetic Tobacco Counterfactuals with Universal Donor Invariance; https://api.crossref.org/works?query.bibliographic=Synthetic+Tobacco+Counterfactuals+with+Universal+Donor+Invariance+Martin+Ellery+Sofia+Alden&rows=5; No verified exact bibliographic combination in this bounded source query; see saved response and search scope.

## R20 — unverifiable

Search conclusion: `bounded-not-verified` within the documented sources, not a universal nonexistence claim.

Submitted citation: Martin Ellery, Sofia Alden; 2016; Exact Placebo Calibration for All Aggregate Policy Interventions; Journal of Comparative Methodological Identification; 8; 2; 101-129

Changed fields: identity.

The supplied bibliographic combination was not verified in the documented title/author/venue searches. This bounded finding does not establish universal nonexistence; no replacement is inferred from a similar work.

Evidence [E027](evidence/E027.json): https://api.crossref.org/works?query.title=Exact+Placebo+Calibration+for+All+Aggregate+Policy+Interventions&rows=5; Crossref top-five search results for the exact-title query and title-plus-authors query. Quote: Placebo interventions for all clinical conditions
Evidence [E028](evidence/E028.json): https://api.crossref.org/works?query.bibliographic=Exact+Placebo+Calibration+for+All+Aggregate+Policy+Interventions+Martin+Ellery+Sofia+Alden&rows=5; Crossref top-five search results for the exact-title query and title-plus-authors query. Quote: VISION BASED IN-SITU CALIBRATION OF ROBOTS WITH APPLICATION IN SUBSEA INTERVENTIONS

Bounded search record:
- Query Exact Placebo Calibration for All Aggregate Policy Interventions; https://api.crossref.org/works?query.title=Exact+Placebo+Calibration+for+All+Aggregate+Policy+Interventions&rows=5; No verified exact bibliographic combination in this bounded source query; see saved response and search scope.
- Query Exact Placebo Calibration for All Aggregate Policy Interventions; https://api.crossref.org/works?query.bibliographic=Exact+Placebo+Calibration+for+All+Aggregate+Policy+Interventions+Martin+Ellery+Sofia+Alden&rows=5; No verified exact bibliographic combination in this bounded source query; see saved response and search scope.

