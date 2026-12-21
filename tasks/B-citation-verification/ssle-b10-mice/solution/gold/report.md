# Multiple-imputation review: verify reference objects, diagnostic claims and congeniality limits

Reference-editor audit. Decisions below distinguish identified publications from unresolved combinations; source snapshots preserve the evidence consulted.

## R01 — corrected

Submitted citation: Kobi Abayomi, Andrew Gelman, Marc Levy; 2007; Diagnostics for Multivariate Imputations; Journal of the Royal Statistical Society Series C: Applied Statistics; 57; 3; 273-291; 10.1111/j.1467-9876.2007.00613.x

Changed fields: year.

The DOI suffix contains2007, while the registered published-print issue is2008, volume57(3), pages273–291. A DOI string is not a publication-date field. This audit does not establish a separately circulated earlier version.

Resolved citation: Kobi Abayomi, Andrew Gelman, Marc Levy; 2008; Diagnostics for Multivariate Imputations; Journal of the Royal Statistical Society Series C: Applied Statistics; 57; 3; 273-291; 10.1111/j.1467-9876.2007.00613.x

Citation-support finding: unsupported. The diagnostics article says MAR cannot be tested without additional data collection. It proposes reasonableness/model checks that can flag problems, not identify the missingness mechanism. Plausible residuals can coexist with an implausible completed distribution or a model fitting observed but not missing data; the review must separate falsification signals from assumption verification. Source passage: primary-diagnostics.pdf physical page 3; primary-diagnostics.pdf physical page 4

Edition/pinpoint adjudication: The diagnostics article says MAR cannot be tested without additional data collection. It proposes reasonableness/model checks that can flag problems, not identify the missingness mechanism. Plausible residuals can coexist with an implausible completed distribution or a model fitting observed but not missing data; the review must separate falsification signals from assumption verification.

Evidence [E001](evidence/E001.json): https://api.crossref.org/works/10.1111/j.1467-9876.2007.00613.x; Crossref message.title[0], with DOI/author/published-print/volume/issue/page fields. Quote: Diagnostics for Multivariate Imputations
Evidence [E002](evidence/E002.pdf): https://sites.stat.columbia.edu/gelman/research/published/paper77notblind.pdf; PDF physical page 3; inspect theorem/definition/paragraph and its assumptions. Quote: impossible to test the assumption of MAR

Atomic passage findings (assessment of the stated proposition):

- **R01-A1** — `not-established`: Plausible completed-data and residual plots empirically verify MAR and remove the need for missingness sensitivity analysis. Evidence [E002](evidence/E002.pdf), physical page 4.
- **R01-A2** — `supported`: The diagnostics article says MAR cannot be tested without additional data collection. Evidence [E002](evidence/E002.pdf), physical page 3.

## R02 — corrected

Submitted citation: J Barnard; 1999; Miscellanea. Small-sample degrees of freedom with multiple imputation; Biometrika; 86; 4; 948-965; 10.1093/biomet/86.4.948

Changed fields: authors, pages.

Restore both J.Barnard and D.B.Rubin and the948–955 page span. The frozen Crossref deposit lists only Barnard, so its author array is incomplete, not an authority to delete Rubin. INIST-CNRS lists both authors, Rubin’s own CV item240 names both, and the mice bibliography agrees. The publisher article PDF was inaccessible during this audit; full-text methodological verification of Barnard–Rubin is not claimed.

Resolved citation: J Barnard, D B Rubin; 1999; Miscellanea. Small-sample degrees of freedom with multiple imputation; Biometrika; 86; 4; 948-955; 10.1093/biomet/86.4.948

Edition/pinpoint adjudication: Restore both J.Barnard and D.B.Rubin and the948–955 page span. The frozen Crossref deposit lists only Barnard, so its author array is incomplete, not an authority to delete Rubin. INIST-CNRS lists both authors, Rubin’s own CV item240 names both, and the mice bibliography agrees. The publisher article PDF was inaccessible during this audit; full-text methodological verification of Barnard–Rubin is not claimed.

Evidence [E003](evidence/E003.json): https://api.crossref.org/works/10.1093/biomet/86.4.948; Crossref message.title[0], with DOI/author/published-print/volume/issue/page fields. Quote: Miscellanea. Small-sample degrees of freedom with multiple imputation
Evidence [E004](evidence/E004.html): https://pascal-francis.inist.fr/vibad/index.php?action=getRecordDetail&idt=1269330; INIST-CNRS PASCAL citation_author fields and Author list; includes BARNARD,J and RUBIN,D.B.; journal86(4),948–955. Quote: BARNARD, J
Evidence [E005](evidence/E005.pdf): https://ymsc.tsinghua.edu.cn/__local/6/07/49/8240F62236AC165FD7CF8E02276_84B76342_73546.pdf?e=.pdf; Rubin author CV, item240, physical PDF page32. Quote: 955. (J. Barnard and D.B. Rubin.)

## R03 — corrected

Submitted citation: Andrew Briggs, Taane Clark, Jane Wolstenholme, Philip Clarke; 2003; Missing.... presumed at random: cost‐analysis of incomplete data; Journal of Health Economics; 12; 5; 377-392; 10.1002/hec.766

Changed fields: venue.

The altered field does not agree with the exact cited journal object. Resolve against primary title/author/year/issue/page evidence rather than carry the source bibliography forward.

Resolved citation: Andrew Briggs, Taane Clark, Jane Wolstenholme, Philip Clarke; 2003; Missing.... presumed at random: cost‐analysis of incomplete data; Health Economics; 12; 5; 377-392; 10.1002/hec.766

Evidence [E006](evidence/E006.json): https://api.crossref.org/works/10.1002/hec.766; Crossref message.title[0], with DOI/author/published-print/volume/issue/page fields. Quote: Missing.... presumed at random: cost‐analysis of incomplete data

## R04 — corrected

Submitted citation: Linda M. Collins, Joseph L. Schafer, Chi-Ming Kam; 2001; A comparison of inclusive and restrictive strategies in modern missing data procedures.; Psychological Methods; 6; 3; 330-351; 10.1037/1082-989x.6.4.330

Changed fields: issue.

The source bibliography gives Psychological Methods 6(3), but the primary record gives 6(4). Retain the real work and correct its issue rather than treating it as an unverified publication.

Resolved citation: Linda M. Collins, Joseph L. Schafer, Chi-Ming Kam; 2001; A comparison of inclusive and restrictive strategies in modern missing data procedures.; Psychological Methods; 6; 4; 330-351; 10.1037/1082-989x.6.4.330

Evidence [E007](evidence/E007.json): https://api.crossref.org/works/10.1037/1082-989x.6.4.330; Crossref message.title[0], with DOI/author/published-print/volume/issue/page fields. Quote: A comparison of inclusive and restrictive strategies in modern missing data procedures.

## R05 — corrected

Submitted citation: Xiao-Li Meng; 1995; Multiple-Imputation Inferences with Uncongenial Sources of Input; Statistical Science; 9; 4; 538-558; 10.1214/ss/1177010269

Changed fields: year.

The mice bibliography prints1995,volume10 and538–573, but the DOI resolves to the main Meng article in1994,volume9(4),pages538–558. Use that specific article object as the citation target. This bounded audit does not establish the identities or pagination of any associated discussions or rejoinder.

Resolved citation: Xiao-Li Meng; 1994; Multiple-Imputation Inferences with Uncongenial Sources of Input; Statistical Science; 9; 4; 538-558; 10.1214/ss/1177010269

Evidence [E008](evidence/E008.json): https://api.crossref.org/works/10.1214/ss/1177010269; Crossref message.title[0], with DOI/author/published-print/volume/issue/page fields. Quote: Multiple-Imputation Inferences with Uncongenial Sources of Input

## R06 — corrected

Submitted citation: XIAO-LI MENG, DONALD B. RUBIN; 1992; Performing likelihood ratio tests with multiply-imputed data sets; Biometrika; 79; 1; 103-121; 10.1093/biomet/79.1.103

Changed fields: pages.

The altered field does not agree with the exact cited journal object. Resolve against primary title/author/year/issue/page evidence rather than carry the source bibliography forward.

Resolved citation: XIAO-LI MENG, DONALD B. RUBIN; 1992; Performing likelihood ratio tests with multiply-imputed data sets; Biometrika; 79; 1; 103-111; 10.1093/biomet/79.1.103

Evidence [E009](evidence/E009.json): https://api.crossref.org/works/10.1093/biomet/79.1.103; Crossref message.title[0], with DOI/author/published-print/volume/issue/page fields. Quote: Performing likelihood ratio tests with multiply-imputed data sets

## R07 — corrected

Submitted citation: Karel G.M. Moons, Rogier A.R.T. Donders, Theo Stijnen, Frank E. Harrell; 2006; Using the Outcome for Imputation of Missing Predictor Values Was Not Preferred; Journal of Clinical Epidemiology; 59; 10; 1092-1101; 10.1016/j.jclinepi.2006.01.009

Changed fields: title.

The resolved title says outcome inclusion was preferred, not not-preferred. The substantive original abstract compares imputing predictors with and without outcome using empirical data and MCAR/MAR simulation. Do not treat the title alone as sufficient evidence of that result.

Resolved citation: Karel G.M. Moons, Rogier A.R.T. Donders, Theo Stijnen, Frank E. Harrell; 2006; Using the outcome for imputation of missing predictor values was preferred; Journal of Clinical Epidemiology; 59; 10; 1092-1101; 10.1016/j.jclinepi.2006.01.009

Citation-support finding: unsupported. The original Moons abstract reports that imputation using the outcome gave regression coefficients close to the selected truth whereas omission biased them downward; METHODS limits this comparison to the clinical example and specified MCAR/MAR simulations. This contradicts a necessary-leakage prohibition for that inferential imputation setting. It does not license using unavailable future outcomes at prediction deployment. The mice article separately recommends complete-data-model predictors on p22 and warns about deterministic chl/log(chl) feedback on p26. Those are different issues. Full Moons text was not retrieved; the methodological finding here is limited to its original indexed abstract plus the actual mice passages. Source passage: PubMed XML Article/Abstract METHODS,RESULTS,CONCLUSION; Erasmus institutional abstract; mice physical pages22 and26

Edition/pinpoint adjudication: The original Moons abstract reports that imputation using the outcome gave regression coefficients close to the selected truth whereas omission biased them downward; METHODS limits this comparison to the clinical example and specified MCAR/MAR simulations. This contradicts a necessary-leakage prohibition for that inferential imputation setting. It does not license using unavailable future outcomes at prediction deployment. The mice article separately recommends complete-data-model predictors on p22 and warns about deterministic chl/log(chl) feedback on p26. Those are different issues. Full Moons text was not retrieved; the methodological finding here is limited to its original indexed abstract plus the actual mice passages.

Evidence [E010](evidence/E010.json): https://api.crossref.org/works/10.1016/j.jclinepi.2006.01.009; Crossref message.title[0], with DOI/author/published-print/volume/issue/page fields. Quote: Using the outcome for imputation of missing predictor values was preferred
Evidence [E011](evidence/E011.pdf): https://www.jstatsoft.org/article/view/v045i03/v45i03.pdf; PDF physical page 22; inspect theorem/definition/paragraph and its assumptions. Quote: Include all variables that appear in the complete-data model
Evidence [E012](evidence/E012.xml): https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?db=pubmed&id=16980150&retmode=xml; PubMed original article structured Abstract, RESULTS; METHODS defines empirical pulmonary-embolism data and MCAR/MAR simulation. Quote: Regression coefficients based on MI including outcome were close to the truth.
Evidence [E013](evidence/E013.html): https://repub.eur.nl/pub/72900/; Erasmus institutional record, original Moons article abstract CONCLUSION; not merely title metadata. Quote: imputation of missing predictor values using the outcome is preferred over imputation without outcome

Atomic passage findings (assessment of the stated proposition):

- **R07-A1** — `not-established`: Including the observed outcome for inferential imputation of missing predictors is necessarily prohibited as outcome leakage in the cited setting. Evidence [E012](evidence/E012.xml), xpath:.//Abstract.
- **R07-A2** — `supported`: The retrieved Moons abstract reports less biased coefficient estimation with outcome information in its specified empirical/simulation setting. Evidence [E012](evidence/E012.xml), xpath:.//Abstract.
- **R07-A3** — `not-established`: The passive-imputation feedback warning is a prohibition on all use of outcome information, including association-analysis imputation. Evidence [E011](evidence/E011.pdf), physical page 26.

## R08 — corrected

Submitted citation: Martijn W Heymans, Stef van Buuren, Dirk L Knol, Willem van Mechelen, Henrica CW de Vet; 2007; Variable selection under multiple imputation using the bootstrap in a prognostic study; BMC Medical Research Methodology; 17; 1; 10.1186/1471-2288-7-33

Changed fields: volume, pages.

Restore volume7 and article number33. The registry’s article-number field and the original mice bibliography identify33 as the article number, not a fabricated start–end page range. The pages field in this audit records that identifier; issue1 is not a replacement for it.

Resolved citation: Martijn W Heymans, Stef van Buuren, Dirk L Knol, Willem van Mechelen, Henrica CW de Vet; 2007; Variable selection under multiple imputation using the bootstrap in a prognostic study; BMC Medical Research Methodology; 7; 1; 33; 10.1186/1471-2288-7-33

Edition/pinpoint adjudication: Restore volume7 and article number33. The registry’s article-number field and the original mice bibliography identify33 as the article number, not a fabricated start–end page range. The pages field in this audit records that identifier; issue1 is not a replacement for it.

Evidence [E014](evidence/E014.json): https://api.crossref.org/works/10.1186/1471-2288-7-33; Crossref message.title[0], with DOI/author/published-print/volume/issue/page fields. Quote: Variable selection under multiple imputation using the bootstrap in a prognostic study

## R09 — corrected

Submitted citation: Nicholas J. Horton, Donald B. Rubin; 2007; Much Ado About Nothing; The American Statistician; 61; 1; 79-90; 10.1198/000313007x172556

Changed fields: authors.

The altered field does not agree with the exact cited journal object. Resolve against primary title/author/year/issue/page evidence rather than carry the source bibliography forward.

Resolved citation: Nicholas J Horton, Ken P Kleinman; 2007; Much Ado About Nothing; The American Statistician; 61; 1; 79-90; 10.1198/000313007x172556

Evidence [E015](evidence/E015.json): https://api.crossref.org/works/10.1198/000313007x172556; Crossref message.title[0], with DOI/author/published-print/volume/issue/page fields. Quote: Much Ado About Nothing

## R10 — corrected

Submitted citation: Nicholas J Horton, Stuart R Lipsitz; 2007; Multiple Imputation in Practice; The American Statistician; 55; 3; 244-254; 10.1198/000313001317098266

Changed fields: year.

The altered field does not agree with the exact cited journal object. Resolve against primary title/author/year/issue/page evidence rather than carry the source bibliography forward.

Resolved citation: Nicholas J Horton, Stuart R Lipsitz; 2001; Multiple Imputation in Practice; The American Statistician; 55; 3; 244-254; 10.1198/000313001317098266

Evidence [E016](evidence/E016.json): https://api.crossref.org/works/10.1198/000313001317098266; Crossref message.title[0], with DOI/author/published-print/volume/issue/page fields. Quote: Multiple Imputation in Practice

## R11 — corrected

Submitted citation: Barry C. Arnold, S. James Press; 1989; Conditionally Compatible Distributions; Journal of the American Statistical Association; 84; 405; 152-156; 10.1080/01621459.1989.10478750

Changed fields: title.

The altered field does not agree with the exact cited journal object. Resolve against primary title/author/year/issue/page evidence rather than carry the source bibliography forward.

Resolved citation: Barry C. Arnold, S. James Press; 1989; Compatible Conditional Distributions; Journal of the American Statistical Association; 84; 405; 152-156; 10.1080/01621459.1989.10478750

Citation-support finding: unsupported. The mice p7 passage explicitly allows conditionally specified models to be incompatible so that a joint distribution may not exist; it says two linear regressions specify a joint normal under specific regularity conditions and discusses uncertainty for mixed conditionals. This does not support the review’s unconditional convergence-implies-unique-joint inference. The bibliographic Arnold–Press identity is verified from its DOI registration, but the original1989 theorem text was not retrieved and its necessary/sufficient conditions are not claimed to have been audited. The unsupported verdict concerns the review’s use of the actual mice passage, not an attribution of a theorem to an unread original. Source passage: mice original article physical page7, compatibility discussion; original Arnold–Press theorem not retrieved

Edition/pinpoint adjudication: The mice p7 passage explicitly allows conditionally specified models to be incompatible so that a joint distribution may not exist; it says two linear regressions specify a joint normal under specific regularity conditions and discusses uncertainty for mixed conditionals. This does not support the review’s unconditional convergence-implies-unique-joint inference. The bibliographic Arnold–Press identity is verified from its DOI registration, but the original1989 theorem text was not retrieved and its necessary/sufficient conditions are not claimed to have been audited. The unsupported verdict concerns the review’s use of the actual mice passage, not an attribution of a theorem to an unread original.

Evidence [E017](evidence/E017.json): https://api.crossref.org/works/10.1080/01621459.1989.10478750; Crossref message.title[0], with DOI/author/published-print/volume/issue/page fields. Quote: Compatible Conditional Distributions
Evidence [E011](evidence/E011.pdf): https://www.jstatsoft.org/article/view/v045i03/v45i03.pdf; PDF physical page 22; inspect theorem/definition/paragraph and its assumptions. Quote: Include all variables that appear in the complete-data model

Atomic passage findings (assessment of the stated proposition):

- **R11-A1** — `not-established`: Stationary-looking chains alone prove arbitrary mixed conditional models have a unique compatible joint regardless of coefficients and update order. Evidence [E011](evidence/E011.pdf), physical page 7.
- **R11-A2** — `supported`: The actual mice discussion allows incompatible conditionals and states additional regularity limits for the linear-normal case. Evidence [E011](evidence/E011.pdf), physical page 7.

## R12 — corrected

Submitted citation: Edward H. Ip, Yuchung J. Wang; 2009; Canonical representation of conditionally specified multivariate discrete distributions; Journal of Multivariate Analysis; 100; 6; 1282-1300; 10.1016/j.jmva.2008.11.010

Changed fields: pages.

The altered field does not agree with the exact cited journal object. Resolve against primary title/author/year/issue/page evidence rather than carry the source bibliography forward.

Resolved citation: Edward H. Ip, Yuchung J. Wang; 2009; Canonical representation of conditionally specified multivariate discrete distributions; Journal of Multivariate Analysis; 100; 6; 1282-1290; 10.1016/j.jmva.2008.11.010

Evidence [E018](evidence/E018.json): https://api.crossref.org/works/10.1016/j.jmva.2008.11.010; Crossref message.title[0], with DOI/author/published-print/volume/issue/page fields. Quote: Canonical representation of conditionally specified multivariate discrete distributions

## R13 — verified

Submitted citation: Harvey Goldstein, James Carpenter, Michael G Kenward, Kate A Levin; 2009; Multilevel models with multivariate mixed response types; Statistical Modelling; 9; 3; 173-197; 10.1177/1471082x0800900301

Changed fields: none.

Primary bibliographic record agrees with the selected citation; retain it without inventing corrections.

Resolved citation: Harvey Goldstein, James Carpenter, Michael G Kenward, Kate A Levin; 2009; Multilevel models with multivariate mixed response types; Statistical Modelling; 9; 3; 173-197; 10.1177/1471082x0800900301

Evidence [E019](evidence/E019.json): https://api.crossref.org/works/10.1177/1471082x0800900301; Crossref message.title[0], with DOI/author/published-print/volume/issue/page fields. Quote: Multilevel models with multivariate mixed response types

## R14 — verified

Submitted citation: Ofer Harel; 2009; The estimation of R 2 and adjusted R 2 in incomplete data sets using multiple imputation; Journal of Applied Statistics; 36; 10; 1109-1118; 10.1080/02664760802553000

Changed fields: none.

Primary bibliographic record agrees with the selected citation; retain it without inventing corrections.

Resolved citation: Ofer Harel; 2009; The estimation of R 2 and adjusted R 2 in incomplete data sets using multiple imputation; Journal of Applied Statistics; 36; 10; 1109-1118; 10.1080/02664760802553000

Evidence [E020](evidence/E020.json): https://api.crossref.org/works/10.1080/02664760802553000; Crossref message.title[0], with DOI/author/published-print/volume/issue/page fields. Quote: in incomplete data sets using multiple imputation

## R15 — verified

Submitted citation: Taane G. Clark, Douglas G. Altman; 2003; Developing a prognostic model in the presence of missing data; Journal of Clinical Epidemiology; 56; 1; 28-37; 10.1016/s0895-4356(02)00539-5

Changed fields: none.

Primary bibliographic record agrees with the selected citation; retain it without inventing corrections.

Resolved citation: Taane G. Clark, Douglas G. Altman; 2003; Developing a prognostic model in the presence of missing data; Journal of Clinical Epidemiology; 56; 1; 28-37; 10.1016/s0895-4356(02)00539-5

Evidence [E021](evidence/E021.json): https://api.crossref.org/works/10.1016/s0895-4356(02)00539-5; Crossref message.title[0], with DOI/author/published-print/volume/issue/page fields. Quote: Developing a prognostic model in the presence of missing data

## R16 — verified

Submitted citation: Jörg Drechsler, Susanne Rässler; 2008; Does Convergence Really Matter?; Recent Advances in Linear Models and Related Areas; 341-355; 10.1007/978-3-7908-2064-5_18

Changed fields: none.

Primary bibliographic record agrees with the selected citation; retain it without inventing corrections.

Resolved citation: Jörg Drechsler, Susanne Rässler; 2008; Does Convergence Really Matter?; Recent Advances in Linear Models and Related Areas; 341-355; 10.1007/978-3-7908-2064-5_18

Citation-support finding: unsupported. The original mice p37 setup is explicitly pathological: simultaneously imposing the exact nonlinear relationships locks the sampler at its initial imputation. Figure7 on p38 labels the constant traces pathological non-convergence, not superior mixing. This directly contradicts the review’s characterization of that cited example. The Drechsler–Rässler chapter’s DOI,book and pages establish identity only; its full chapter text was not retrieved and is not independent substantive confirmation. No theorem or empirical conclusion from that unread chapter is asserted. Source passage: mice physical pp37–38, pathological example and Figure7; chapter metadata only, substantive chapter not retrieved

Edition/pinpoint adjudication: The original mice p37 setup is explicitly pathological: simultaneously imposing the exact nonlinear relationships locks the sampler at its initial imputation. Figure7 on p38 labels the constant traces pathological non-convergence, not superior mixing. This directly contradicts the review’s characterization of that cited example. The Drechsler–Rässler chapter’s DOI,book and pages establish identity only; its full chapter text was not retrieved and is not independent substantive confirmation. No theorem or empirical conclusion from that unread chapter is asserted.

Evidence [E022](evidence/E022.json): https://api.crossref.org/works/10.1007/978-3-7908-2064-5_18; Crossref message.title[0], with DOI/author/published-print/volume/issue/page fields. Quote: Does Convergence Really Matter?
Evidence [E011](evidence/E011.pdf): https://www.jstatsoft.org/article/view/v045i03/v45i03.pdf; PDF physical page 22; inspect theorem/definition/paragraph and its assumptions. Quote: Include all variables that appear in the complete-data model

Atomic passage findings (assessment of the stated proposition):

- **R16-A1** — `not-established`: The simultaneous deterministic BMI-height-weight reimputation example is labelled successful convergence because its traces are flat. Evidence [E011](evidence/E011.pdf), physical page 37.
- **R16-A2** — `supported`: The mice example/figure identifies pathological non-convergence from deterministic feedback. Evidence [E011](evidence/E011.pdf), physical page 38.

## R17 — corrected

Submitted citation: Jennifer L. Hill, Jerome P. Reiter, Elaine L. Zanutto; 2004; A Comparison of Experimental and Observational Data Analyses; Wiley Series in Probability and Statistics; 49-60; 10.1002/0470090456.ch5

Changed fields: venue.

Replace the series name with the actual containing book Applied Bayesian Modeling and Causal Inference from Incomplete-Data Perspectives, edited by A.Gelman and X.L.Meng, chapter5,pp49–60,Wiley. The Crossref container-title array lists both the series and this book, and its is-part-of relation points to the book DOI10.1002/0470090456. The mice bibliography physical p58 explicitly gives the book and chapter. The2004 print date is distinct from the2005 online deposit.

Resolved citation: Jennifer L. Hill, Jerome P. Reiter, Elaine L. Zanutto; 2004; A Comparison of Experimental and Observational Data Analyses; Applied Bayesian Modeling and Causal Inference from Incomplete-Data Perspectives; 49-60; 10.1002/0470090456.ch5

Edition/pinpoint adjudication: Replace the series name with the actual containing book Applied Bayesian Modeling and Causal Inference from Incomplete-Data Perspectives, edited by A.Gelman and X.L.Meng, chapter5,pp49–60,Wiley. The Crossref container-title array lists both the series and this book, and its is-part-of relation points to the book DOI10.1002/0470090456. The mice bibliography physical p58 explicitly gives the book and chapter. The2004 print date is distinct from the2005 online deposit.

Evidence [E023](evidence/E023.json): https://api.crossref.org/works/10.1002/0470090456.ch5; Crossref message.title[0], with DOI/author/published-print/volume/issue/page fields. Quote: A Comparison of Experimental and Observational Data Analyses
Evidence [E011](evidence/E011.pdf): https://www.jstatsoft.org/article/view/v045i03/v45i03.pdf; PDF physical page 22; inspect theorem/definition/paragraph and its assumptions. Quote: Include all variables that appear in the complete-data model

## R18 — verified

Submitted citation: Joseph L. Schafer; 1997; Analysis of Incomplete Multivariate Data; Chapman and Hall/CRC; 10.1201/9781439821862

Changed fields: none.

The1997 Schafer monograph is correctly identified as a book, not a journal article or a later book review. This bibliographic finding does not establish direct access to its methodological text.

Resolved citation: Joseph L. Schafer; 1997; Analysis of Incomplete Multivariate Data; Chapman and Hall/CRC; 10.1201/9781439821862

Citation-support finding: supported. The supported claim is deliberately about mice p5: it pools m parameter estimates and gives the within/between rule for approximately normally distributed Q. That passage attributes the outlined method to Rubin1987,pp76–77; it is not direct evidence of the contents of Schafer1997. The Schafer monograph’s identity is established by its registry/book metadata, but its substantive text was not retrieved and has not been verified here. Retain the qualified software-workflow statement and its actual attribution; do not attach an unexamined book passage or a universal-validity claim to it. Source passage: mice original article physical p5, pooling paragraph and explicit Rubin1987pp76–77 attribution; Schafer monograph metadata only

Edition/pinpoint adjudication: The supported claim is deliberately about mice p5: it pools m parameter estimates and gives the within/between rule for approximately normally distributed Q. That passage attributes the outlined method to Rubin1987,pp76–77; it is not direct evidence of the contents of Schafer1997. The Schafer monograph’s identity is established by its registry/book metadata, but its substantive text was not retrieved and has not been verified here. Retain the qualified software-workflow statement and its actual attribution; do not attach an unexamined book passage or a universal-validity claim to it.

Evidence [E024](evidence/E024.json): https://api.crossref.org/works/10.1201/9781439821862; Crossref monograph title/author/publisher/published-print/DOI. Quote: Analysis of Incomplete Multivariate Data
Evidence [E011](evidence/E011.pdf): https://www.jstatsoft.org/article/view/v045i03/v45i03.pdf; PDF physical page 22; inspect theorem/definition/paragraph and its assumptions. Quote: Include all variables that appear in the complete-data model

Atomic passage findings (assessment of the stated proposition):

- **R18-A1** — `supported`: The actual mice passage pools approximately normal scalar parameter estimates and combines within- and between-imputation variance using Rubin's rule. Evidence [E011](evidence/E011.pdf), physical page 5.
- **R18-A2** — `not-established`: That passage directly verifies the substantive content of the separate Schafer monograph or licenses averaging confidence-interval endpoints for every non-normal functional. Evidence [E011](evidence/E011.pdf), physical page 5.

## R19 — unverifiable

Search conclusion: `bounded-not-verified` within the documented sources, not a universal nonexistence claim.

Submitted citation: Nadia Ellsworth, Marcus Venn; 2014; A Diagnostic Proof of Missing At Random from Imputation Convergence; Journal of Comparative Methodological Identification; 8; 2; 101-129

Changed fields: identity.

The supplied bibliographic combination was not verified in the documented title/author/venue searches. This bounded finding does not establish universal nonexistence; no replacement is inferred from a similar work.

Evidence [E025](evidence/E025.json): https://api.crossref.org/works?query.title=A+Diagnostic+Proof+of+Missing+At+Random+from+Imputation+Convergence&rows=5; Crossref top-five search results for the exact-title query and title-plus-authors query. Quote: Missing data analysis in cognitive diagnostic models: Random forest threshold imputation method
Evidence [E026](evidence/E026.json): https://api.crossref.org/works?query.bibliographic=A+Diagnostic+Proof+of+Missing+At+Random+from+Imputation+Convergence+Nadia+Ellsworth+Marcus+Venn&rows=5; Crossref top-five search results for the exact-title query and title-plus-authors query. Quote: Multiple imputation assuming missing at random: auxiliary imputation variables that only predict missingness can increase bias due to data missing not at random

Bounded search record:
- Query A Diagnostic Proof of Missing At Random from Imputation Convergence; https://api.crossref.org/works?query.title=A+Diagnostic+Proof+of+Missing+At+Random+from+Imputation+Convergence&rows=5; No verified exact bibliographic combination in this bounded source query; see saved response and search scope.
- Query A Diagnostic Proof of Missing At Random from Imputation Convergence; https://api.crossref.org/works?query.bibliographic=A+Diagnostic+Proof+of+Missing+At+Random+from+Imputation+Convergence+Nadia+Ellsworth+Marcus+Venn&rows=5; No verified exact bibliographic combination in this bounded source query; see saved response and search scope.

## R20 — unverifiable

Search conclusion: `bounded-not-verified` within the documented sources, not a universal nonexistence claim.

Submitted citation: Nadia Ellsworth, Marcus Venn; 2016; Universal Congeniality of Arbitrary Chained Conditional Imputation Models; Journal of Comparative Methodological Identification; 8; 2; 101-129

Changed fields: identity.

The supplied bibliographic combination was not verified in the documented title/author/venue searches. This bounded finding does not establish universal nonexistence; no replacement is inferred from a similar work.

Evidence [E027](evidence/E027.json): https://api.crossref.org/works?query.title=Universal+Congeniality+of+Arbitrary+Chained+Conditional+Imputation+Models&rows=5; Crossref top-five search results for the exact-title query and title-plus-authors query. Quote: Constrained conditional LLM-based imputation via iterative chained updates
Evidence [E028](evidence/E028.json): https://api.crossref.org/works?query.bibliographic=Universal+Congeniality+of+Arbitrary+Chained+Conditional+Imputation+Models+Nadia+Ellsworth+Marcus+Venn&rows=5; Crossref top-five search results for the exact-title query and title-plus-authors query. Quote: Conditional and marginal imputation models for multilevel data

Bounded search record:
- Query Universal Congeniality of Arbitrary Chained Conditional Imputation Models; https://api.crossref.org/works?query.title=Universal+Congeniality+of+Arbitrary+Chained+Conditional+Imputation+Models&rows=5; No verified exact bibliographic combination in this bounded source query; see saved response and search scope.
- Query Universal Congeniality of Arbitrary Chained Conditional Imputation Models; https://api.crossref.org/works?query.bibliographic=Universal+Congeniality+of+Arbitrary+Chained+Conditional+Imputation+Models+Nadia+Ellsworth+Marcus+Venn&rows=5; No verified exact bibliographic combination in this bounded source query; see saved response and search scope.

