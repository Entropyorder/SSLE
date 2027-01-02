# Heterogeneous-treatment forest review: separate citation identity from causal guarantees

Reference-editor audit. Decisions below distinguish identified publications from unresolved combinations; source snapshots preserve the evidence consulted.

## R01 — corrected

Submitted citation: Susan Athey, Guido Imbens; 2016; Recursive partitioning for heterogeneous causal effects; Annals of Applied Statistics; 113; 27; 7353-7360; 10.1073/pnas.1510489113

Changed fields: venue.

The altered field identifies a different publication object or misstates the official record. Verify the reference identity before interpreting its methodological contribution.

Resolved citation: Susan Athey, Guido Imbens; 2016; Recursive partitioning for heterogeneous causal effects; Proceedings of the National Academy of Sciences; 113; 27; 7353-7360; 10.1073/pnas.1510489113

Evidence [E001](evidence/E001.json): https://api.crossref.org/works/10.1073/pnas.1510489113; Crossref message.title[0], with DOI/author/published-print/volume/issue/page fields. Quote: Recursive partitioning for heterogeneous causal effects

## R02 — corrected

Submitted citation: Susan Athey, Julie Tibshirani, Stefan Wager; 2016; Generalized random forests; The Annals of Statistics; 47; 2; 1148-1178; 10.1214/18-aos1709

Changed fields: year.

The source manuscript cites the 2016 arXiv preprint; this audit row specifically supplies the final Annals of Statistics DOI/volume/pages. The final publication is 2019, even though its DOI string contains 18 and the first preprint was 2016.

Resolved citation: Susan Athey, Julie Tibshirani, Stefan Wager; 2019; Generalized random forests; The Annals of Statistics; 47; 2; 1148-1178; 10.1214/18-aos1709

Citation-support finding: unsupported. The GRF source separates estimating a local moment from identification: the partially linear setup assumes treatment independent of unobservables conditionally on X, equivalent for binary W to unconfoundedness. It explicitly calls for more sophisticated identification strategies when exogeneity fails, including a separate instrumental-variable section. A numerical moment solution does not certify the causal estimand. Source passage: primary-grf.pdf physical page 20

Edition/pinpoint adjudication: The GRF source separates estimating a local moment from identification: the partially linear setup assumes treatment independent of unobservables conditionally on X, equivalent for binary W to unconfoundedness. It explicitly calls for more sophisticated identification strategies when exogeneity fails, including a separate instrumental-variable section. A numerical moment solution does not certify the causal estimand.

Evidence [E002](evidence/E002.json): https://api.crossref.org/works/10.1214/18-aos1709; Crossref message.title[0], with DOI/author/published-print/volume/issue/page fields. Quote: Generalized random forests
Evidence [E003](evidence/E003.pdf): https://arxiv.org/pdf/1610.01271; PDF physical page 20; inspect theorem/definition/paragraph and its assumptions. Quote: When
exogeneity does not hold, more sophisticated identiﬁcation strategies are needed

Atomic passage findings (assessment of the stated proposition):

- **R02-A1** — `not-established`: Solving the GRF local moment equation or using adaptive weights makes exogeneity optional for causal treatment-effect identification. Evidence [E003](evidence/E003.pdf), physical page 20.
- **R02-A2** — `supported`: The binary-treatment causal interpretation explicitly uses conditional exogeneity/unconfoundedness. Evidence [E003](evidence/E003.pdf), physical page 20.

## R03 — corrected

Submitted citation: Richard Berk, Lawrence Brown, Andreas Buja, Kai Zhang, Linda Zhao; 2013; Valid post-selection inference; The Annals of Statistics; 41; 2; 802-827; 10.1214/12-aos1077

Changed fields: pages.

The altered field identifies a different publication object or misstates the official record. Verify the reference identity before interpreting its methodological contribution.

Resolved citation: Richard Berk, Lawrence Brown, Andreas Buja, Kai Zhang, Linda Zhao; 2013; Valid post-selection inference; The Annals of Statistics; 41; 2; 802-837; 10.1214/12-aos1077

Evidence [E004](evidence/E004.json): https://api.crossref.org/works/10.1214/12-aos1077; Crossref message.title[0], with DOI/author/published-print/volume/issue/page fields. Quote: Valid post-selection inference

## R04 — corrected

Submitted citation: Debopam Bhattacharya, Pascaline Dupas; 2012; Inferring Welfare-Maximizing Average Treatment Effects Under Budget Constraints; Journal of Econometrics; 167; 1; 168-196; 10.1016/j.jeconom.2011.11.007

Changed fields: title.

The altered field identifies a different publication object or misstates the official record. Verify the reference identity before interpreting its methodological contribution.

Resolved citation: Debopam Bhattacharya, Pascaline Dupas; 2012; Inferring welfare maximizing treatment assignment under budget constraints; Journal of Econometrics; 167; 1; 168-196; 10.1016/j.jeconom.2011.11.007

Evidence [E005](evidence/E005.json): https://api.crossref.org/works/10.1016/j.jeconom.2011.11.007; Crossref message.title[0], with DOI/author/published-print/volume/issue/page fields. Quote: Inferring welfare maximizing treatment assignment under budget constraints

## R05 — corrected

Submitted citation: Gérard Biau, Leo Breiman; 2010; On the layered nearest neighbour estimate, the bagged nearest neighbour estimate and the random forest method in regression and classification; Journal of Multivariate Analysis; 101; 10; 2499-2518; 10.1016/j.jmva.2010.06.019

Changed fields: authors.

The altered field identifies a different publication object or misstates the official record. Verify the reference identity before interpreting its methodological contribution.

Resolved citation: Gérard Biau, Luc Devroye; 2010; On the layered nearest neighbour estimate, the bagged nearest neighbour estimate and the random forest method in regression and classification; Journal of Multivariate Analysis; 101; 10; 2499-2518; 10.1016/j.jmva.2010.06.019

Evidence [E006](evidence/E006.json): https://api.crossref.org/works/10.1016/j.jmva.2010.06.019; Crossref message.title[0], with DOI/author/published-print/volume/issue/page fields. Quote: On the layered nearest neighbour estimate, the bagged nearest neighbour estimate and the random forest method in regression and classification

## R06 — corrected

Submitted citation: Leo Breiman; 2001; Bagging predictors; Machine Learning; 24; 2; 123-140; 10.1007/bf00058655

Changed fields: year.

The altered field identifies a different publication object or misstates the official record. Verify the reference identity before interpreting its methodological contribution.

Resolved citation: Leo Breiman; 1996; Bagging predictors; Machine Learning; 24; 2; 123-140; 10.1007/bf00058655

Evidence [E007](evidence/E007.json): https://api.crossref.org/works/10.1007/bf00058655; Crossref message.title[0], with DOI/author/published-print/volume/issue/page fields. Quote: Bagging predictors

## R07 — corrected

Submitted citation: Leo Breiman; 2001; Random Forests; Machine Learning; 45; 1; 5-32; 10.1007/BF00058655

Changed fields: doi.

The supplied DOI resolves to Bagging Predictors (1996), not Random Forests (2001). A real resolving DOI cannot validate a different title.

Resolved citation: Leo Breiman; 2001; Random Forests; Machine Learning; 45; 1; 5-32; 10.1023/a:1010933404324

Citation-support finding: unsupported. Theorem 8 centers on the forest’s expectation, whereas Theorem 1 adds a lower growth bound beta_min controlling bias relative to variance and centers on the true response. The manuscript itself gives a boundary-point counterexample where a Gaussian limit exists yet intervals miss mu(x). A causal interval additionally needs the causal theorem assumptions; the two centerings cannot be interchanged. Source passage: source-paper.pdf physical page 17; source-paper.pdf physical page 13

Edition/pinpoint adjudication: Theorem 8 centers on the forest’s expectation, whereas Theorem 1 adds a lower growth bound beta_min controlling bias relative to variance and centers on the true response. The manuscript itself gives a boundary-point counterexample where a Gaussian limit exists yet intervals miss mu(x). A causal interval additionally needs the causal theorem assumptions; the two centerings cannot be interchanged.

Evidence [E008](evidence/E008.json): https://api.crossref.org/works/10.1023/a:1010933404324; Crossref message.title[0], with DOI/author/published-print/volume/issue/page fields. Quote: Random Forests
Evidence [E009](evidence/E009.pdf): https://arxiv.org/pdf/1510.04342; PDF physical page 17; inspect theorem/definition/paragraph and its assumptions. Quote: Theorem 8.

Atomic passage findings (assessment of the stated proposition):

- **R07-A1** — `not-established`: Theorem 8 Gaussian fluctuation around the forest expectation can be substituted for a true-effect-centered interval without a bias condition. Evidence [E009](evidence/E009.pdf), physical page 17.
- **R07-A2** — `supported`: Theorem 1 adds a growth/bias restriction that is not supplied by the upper subsample-size condition alone. Evidence [E009](evidence/E009.pdf), physical page 13.

## R08 — corrected

Submitted citation: Leo Breiman; 2001; Statistical Modeling: The Two Cultures (with comments and a rejoinder by the author); Machine Learning; 16; 3; 199-231; 10.1214/ss/1009213726

Changed fields: venue.

The altered field identifies a different publication object or misstates the official record. Verify the reference identity before interpreting its methodological contribution.

Resolved citation: Leo Breiman; 2001; Statistical Modeling: The Two Cultures (with comments and a rejoinder by the author); Statistical Science; 16; 3; 199-231; 10.1214/ss/1009213726

Evidence [E010](evidence/E010.json): https://api.crossref.org/works/10.1214/ss/1009213726; Crossref message.title[0], with DOI/author/published-print/volume/issue/page fields. Quote: Statistical Modeling: The Two Cultures (with comments and a rejoinder by the author)

## R09 — corrected

Submitted citation: Peter Bühlmann, Bin Yu; 2002; Analyzing bagging; The Annals of Statistics; 31; 4; 927-961; 10.1214/aos/1031689014

Changed fields: volume.

The altered field identifies a different publication object or misstates the official record. Verify the reference identity before interpreting its methodological contribution.

Resolved citation: Peter Bühlmann, Bin Yu; 2002; Analyzing bagging; The Annals of Statistics; 30; 4; 927-961; 10.1214/aos/1031689014

Citation-support finding: unsupported. The source assumes enough trees that forest Monte Carlo variability is negligible and measures training-sample variation. Its correction is for subsampling without replacement; exact finite-sample unbiasedness is shown for trivial no-split trees, not all forests. Neither the correction nor variance consistency removes smoothing bias or justifies fixed-small-B total intervals. Source passage: source-paper.pdf physical page 7; source-paper.pdf physical page 17

Edition/pinpoint adjudication: The source assumes enough trees that forest Monte Carlo variability is negligible and measures training-sample variation. Its correction is for subsampling without replacement; exact finite-sample unbiasedness is shown for trivial no-split trees, not all forests. Neither the correction nor variance consistency removes smoothing bias or justifies fixed-small-B total intervals.

Evidence [E011](evidence/E011.json): https://api.crossref.org/works/10.1214/aos/1031689014; Crossref message.title[0], with DOI/author/published-print/volume/issue/page fields. Quote: Analyzing bagging
Evidence [E009](evidence/E009.pdf): https://arxiv.org/pdf/1510.04342; PDF physical page 17; inspect theorem/definition/paragraph and its assumptions. Quote: Theorem 8.

Atomic passage findings (assessment of the stated proposition):

- **R09-A1** — `not-established`: The subsampling correction removes all finite-small-B Monte Carlo variation and general smoothing bias. Evidence [E009](evidence/E009.pdf), physical page 17.
- **R09-A2** — `supported`: The infinitesimal-jackknife analysis assumes enough trees that forest Monte Carlo variation is negligible and addresses training-sample variation. Evidence [E009](evidence/E009.pdf), physical page 7.

## R10 — corrected

Submitted citation: Hugh A. Chipman, Edward I. George, Robert E. McCulloch; 2010; BART: Boosted Additive Regression Trees; The Annals of Applied Statistics; 4; 1; 266-298; 10.1214/09-aoas285

Changed fields: title.

The altered field identifies a different publication object or misstates the official record. Verify the reference identity before interpreting its methodological contribution.

Resolved citation: Hugh A. Chipman, Edward I. George, Robert E. McCulloch; 2010; BART: Bayesian additive regression trees; The Annals of Applied Statistics; 4; 1; 266-298; 10.1214/09-aoas285

Evidence [E012](evidence/E012.json): https://api.crossref.org/works/10.1214/09-aoas285; Crossref message.title[0], with DOI/author/published-print/volume/issue/page fields. Quote: BART: Bayesian additive regression trees

## R11 — corrected

Submitted citation: Richard K. Crump, V. Joseph Hotz, Guido W. Imbens, Oscar A. Mitnik; 2008; Nonparametric Tests for Treatment Effect Heterogeneity; Review of Economics and Statistics; 90; 3; 389-415; 10.1162/rest.90.3.389

Changed fields: pages.

The altered field identifies a different publication object or misstates the official record. Verify the reference identity before interpreting its methodological contribution.

Resolved citation: Richard K. Crump, V. Joseph Hotz, Guido W. Imbens, Oscar A. Mitnik; 2008; Nonparametric Tests for Treatment Effect Heterogeneity; Review of Economics and Statistics; 90; 3; 389-405; 10.1162/rest.90.3.389

Evidence [E013](evidence/E013.json): https://api.crossref.org/works/10.1162/rest.90.3.389; Crossref message.title[0], with DOI/author/published-print/volume/issue/page fields. Quote: Nonparametric Tests for Treatment Effect Heterogeneity

## R12 — corrected

Submitted citation: D. P. Green, H. L. Kern; 2014; Modeling Heterogeneous Treatment Effects in Survey Experiments with Bayesian Additive Regression Trees; Public Opinion Quarterly; 76; 3; 491-511; 10.1093/poq/nfs036

Changed fields: year.

The altered field identifies a different publication object or misstates the official record. Verify the reference identity before interpreting its methodological contribution.

Resolved citation: D. P. Green, H. L. Kern; 2012; Modeling Heterogeneous Treatment Effects in Survey Experiments with Bayesian Additive Regression Trees; Public Opinion Quarterly; 76; 3; 491-511; 10.1093/poq/nfs036

Evidence [E014](evidence/E014.json): https://api.crossref.org/works/10.1093/poq/nfs036; Crossref message.title[0], with DOI/author/published-print/volume/issue/page fields. Quote: Modeling Heterogeneous Treatment Effects in Survey Experiments with Bayesian Additive Regression Trees

## R13 — verified

Submitted citation: Jennifer L. Hill; 2011; Bayesian Nonparametric Modeling for Causal Inference; Journal of Computational and Graphical Statistics; 20; 1; 217-240; 10.1198/jcgs.2010.08162

Changed fields: none.

Primary bibliographic record agrees with the selected citation; retain it without inventing corrections.

Resolved citation: Jennifer L. Hill; 2011; Bayesian Nonparametric Modeling for Causal Inference; Journal of Computational and Graphical Statistics; 20; 1; 217-240; 10.1198/jcgs.2010.08162

Evidence [E015](evidence/E015.json): https://api.crossref.org/works/10.1198/jcgs.2010.08162; Crossref message.title[0], with DOI/author/published-print/volume/issue/page fields. Quote: Bayesian Nonparametric Modeling for Causal Inference

## R14 — verified

Submitted citation: Keisuke Hirano, Guido W. Imbens, Geert Ridder; 2003; Efficient Estimation of Average Treatment Effects Using the Estimated Propensity Score; Econometrica; 71; 4; 1161-1189; 10.1111/1468-0262.00442

Changed fields: none.

Primary bibliographic record agrees with the selected citation; retain it without inventing corrections.

Resolved citation: Keisuke Hirano, Guido W. Imbens, Geert Ridder; 2003; Efficient Estimation of Average Treatment Effects Using the Estimated Propensity Score; Econometrica; 71; 4; 1161-1189; 10.1111/1468-0262.00442

Citation-support finding: qualified. The first statement is supported: resampled I/J assignments let points serve different roles across trees. The second violates the per-tree honesty condition forbidding the same response from split selection and within-leaf effect estimation. The averaging argument does not repair within-tree adaptive reuse; distinguish tree-level and ensemble-level conditioning. Source passage: source-paper.pdf physical page 8; source-paper.pdf physical page 8

Edition/pinpoint adjudication: The first statement is supported: resampled I/J assignments let points serve different roles across trees. The second violates the per-tree honesty condition forbidding the same response from split selection and within-leaf effect estimation. The averaging argument does not repair within-tree adaptive reuse; distinguish tree-level and ensemble-level conditioning.

Evidence [E016](evidence/E016.json): https://api.crossref.org/works/10.1111/1468-0262.00442; Crossref message.title[0], with DOI/author/published-print/volume/issue/page fields. Quote: Efficient Estimation of Average Treatment Effects Using the Estimated Propensity Score
Evidence [E009](evidence/E009.pdf): https://arxiv.org/pdf/1510.04342; PDF physical page 17; inspect theorem/definition/paragraph and its assumptions. Quote: Theorem 8.

Atomic passage findings (assessment of the stated proposition):

- **R14-A1** — `supported`: An observation may serve different split/estimation roles across different resampled trees without violating per-tree honesty. Evidence [E009](evidence/E009.pdf), physical page 8.
- **R14-A2** — `not-established`: The same response can be used for both split selection and within-leaf effect estimation in one honest tree merely because subsampling is randomized. Evidence [E009](evidence/E009.pdf), physical page 8.

## R15 — verified

Submitted citation: Kosuke Imai, Marc Ratkovic; 2013; Estimating treatment effect heterogeneity in randomized program evaluation; The Annals of Applied Statistics; 7; 1; 443-470; 10.1214/12-aoas593

Changed fields: none.

Primary bibliographic record agrees with the selected citation; retain it without inventing corrections.

Resolved citation: Kosuke Imai, Marc Ratkovic; 2013; Estimating treatment effect heterogeneity in randomized program evaluation; The Annals of Applied Statistics; 7; 1; 443-470; 10.1214/12-aoas593

Evidence [E017](evidence/E017.json): https://api.crossref.org/works/10.1214/12-aoas593; Crossref message.title[0], with DOI/author/published-print/volume/issue/page fields. Quote: Estimating treatment effect heterogeneity in randomized program evaluation

## R16 — verified

Submitted citation: Yi Lin, Yongho Jeon; 2006; Random Forests and Adaptive Nearest Neighbors; Journal of the American Statistical Association; 101; 474; 578-590; 10.1198/016214505000001230

Changed fields: none.

Primary bibliographic record agrees with the selected citation; retain it without inventing corrections.

Resolved citation: Yi Lin, Yongho Jeon; 2006; Random Forests and Adaptive Nearest Neighbors; Journal of the American Statistical Association; 101; 474; 578-590; 10.1198/016214505000001230

Evidence [E018](evidence/E018.json): https://api.crossref.org/works/10.1198/016214505000001230; Crossref message.title[0], with DOI/author/published-print/volume/issue/page fields. Quote: Random Forests and Adaptive Nearest Neighbors

## R17 — verified

Submitted citation: Charles F. Manski; 2004; Statistical Treatment Rules for Heterogeneous Populations; Econometrica; 72; 4; 1221-1246; 10.1111/j.1468-0262.2004.00530.x

Changed fields: none.

Primary bibliographic record agrees with the selected citation; retain it without inventing corrections.

Resolved citation: Charles F. Manski; 2004; Statistical Treatment Rules for Heterogeneous Populations; Econometrica; 72; 4; 1221-1246; 10.1111/j.1468-0262.2004.00530.x

Evidence [E019](evidence/E019.json): https://api.crossref.org/works/10.1111/j.1468-0262.2004.00530.x; Crossref message.title[0], with DOI/author/published-print/volume/issue/page fields. Quote: Statistical Treatment Rules for Heterogeneous Populations

## R18 — verified

Submitted citation: PAUL R. ROSENBAUM, DONALD B. RUBIN; 1983; The central role of the propensity score in observational studies for causal effects; Biometrika; 70; 1; 41-55; 10.1093/biomet/70.1.41

Changed fields: none.

Primary bibliographic record agrees with the selected citation; retain it without inventing corrections.

Resolved citation: PAUL R. ROSENBAUM, DONALD B. RUBIN; 1983; The central role of the propensity score in observational studies for causal effects; Biometrika; 70; 1; 41-55; 10.1093/biomet/70.1.41

Citation-support finding: unsupported. The causal definition explicitly requires at least k observations from each treatment group in the estimation leaf and adapts regularity to the rare assignment. Overall overlap does not substitute for this leaf-level count condition. The proof’s local conditional means use both within-leaf treatment sets, so a regression-leaf total-count citation is insufficient. Source passage: source-paper.pdf physical page 18

Edition/pinpoint adjudication: The causal definition explicitly requires at least k observations from each treatment group in the estimation leaf and adapts regularity to the rare assignment. Overall overlap does not substitute for this leaf-level count condition. The proof’s local conditional means use both within-leaf treatment sets, so a regression-leaf total-count citation is insufficient.

Evidence [E020](evidence/E020.json): https://api.crossref.org/works/10.1093/biomet/70.1.41; Crossref message.title[0], with DOI/author/published-print/volume/issue/page fields. Quote: The central role of the propensity score in observational studies for causal effects
Evidence [E009](evidence/E009.pdf): https://arxiv.org/pdf/1510.04342; PDF physical page 17; inspect theorem/definition/paragraph and its assumptions. Quote: Theorem 8.

Atomic passage findings (assessment of the stated proposition):

- **R18-A1** — `not-established`: A causal estimation leaf needs only k observations in total, even if the rare treatment arm contributes one observation. Evidence [E009](evidence/E009.pdf), physical page 18.
- **R18-A2** — `supported`: The causal-tree definition requires at least k observations from each treatment group in the estimation leaf. Evidence [E009](evidence/E009.pdf), physical page 18.

## R19 — unverifiable

Search conclusion: `bounded-not-verified` within the documented sources, not a universal nonexistence claim.

Submitted citation: Celia Hartwell, Adrian Keene; 2014; Honest Forest Identification Without Treatment Assignment Assumptions; Journal of Comparative Methodological Identification; 8; 2; 101-129

Changed fields: identity.

The supplied bibliographic combination was not verified in the documented title/author/venue searches. This bounded finding does not establish universal nonexistence; no replacement is inferred from a similar work.

Evidence [E021](evidence/E021.json): https://api.crossref.org/works?query.title=Honest+Forest+Identification+Without+Treatment+Assignment+Assumptions&rows=5; Crossref top-five search results for the exact-title query and title-plus-authors query. Quote: Output error identification without SPR assumptions
Evidence [E022](evidence/E022.json): https://api.crossref.org/works?query.bibliographic=Honest+Forest+Identification+Without+Treatment+Assignment+Assumptions+Celia+Hartwell+Adrian+Keene&rows=5; Crossref top-five search results for the exact-title query and title-plus-authors query. Quote: Identification of Causal Direct-Indirect Effects Without Untestable Assumptions

Bounded search record:
- Query Honest Forest Identification Without Treatment Assignment Assumptions; https://api.crossref.org/works?query.title=Honest+Forest+Identification+Without+Treatment+Assignment+Assumptions&rows=5; No verified exact bibliographic combination in this bounded source query; see saved response and search scope.
- Query Honest Forest Identification Without Treatment Assignment Assumptions; https://api.crossref.org/works?query.bibliographic=Honest+Forest+Identification+Without+Treatment+Assignment+Assumptions+Celia+Hartwell+Adrian+Keene&rows=5; No verified exact bibliographic combination in this bounded source query; see saved response and search scope.

## R20 — unverifiable

Search conclusion: `bounded-not-verified` within the documented sources, not a universal nonexistence claim.

Submitted citation: Celia Hartwell, Adrian Keene; 2016; Universal Individual Causal Effects from Prediction Forests; Journal of Comparative Methodological Identification; 8; 2; 101-129

Changed fields: identity.

The supplied bibliographic combination was not verified in the documented title/author/venue searches. This bounded finding does not establish universal nonexistence; no replacement is inferred from a similar work.

Evidence [E023](evidence/E023.json): https://api.crossref.org/works?query.title=Universal+Individual+Causal+Effects+from+Prediction+Forests&rows=5; Crossref top-five search results for the exact-title query and title-plus-authors query. Quote: Universal prediction of individual sequences
Evidence [E024](evidence/E024.json): https://api.crossref.org/works?query.bibliographic=Universal+Individual+Causal+Effects+from+Prediction+Forests+Celia+Hartwell+Adrian+Keene&rows=5; Crossref top-five search results for the exact-title query and title-plus-authors query. Quote: Modified Causal Forests for Estimating Heterogeneous Causal Effects

Bounded search record:
- Query Universal Individual Causal Effects from Prediction Forests; https://api.crossref.org/works?query.title=Universal+Individual+Causal+Effects+from+Prediction+Forests&rows=5; No verified exact bibliographic combination in this bounded source query; see saved response and search scope.
- Query Universal Individual Causal Effects from Prediction Forests; https://api.crossref.org/works?query.bibliographic=Universal+Individual+Causal+Effects+from+Prediction+Forests+Celia+Hartwell+Adrian+Keene&rows=5; No verified exact bibliographic combination in this bounded source query; see saved response and search scope.

