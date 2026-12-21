# Election-registration methods review: disambiguate synthetic-control citations and publication objects

Reference-editor audit. Decisions below distinguish identified publications from unresolved combinations; source snapshots preserve the evidence consulted.

## R01 — corrected

Submitted citation: Alberto Abadie; 2005; Nonparametric Difference-in-Differences Estimators; The Review of Economic Studies; 72; 1; 1-19; 10.1111/0034-6527.00321

Changed fields: title.

The cited work is Abadie’s semiparametric DID article, not a nonparametric estimator article.

Resolved citation: Alberto Abadie; 2005; Semiparametric Difference-in-Differences Estimators; The Review of Economic Studies; 72; 1; 1-19; 10.1111/0034-6527.00321

Edition/pinpoint adjudication: The cited work is Abadie’s semiparametric DID article, not a nonparametric estimator article.

Evidence [E001](evidence/E001.json): https://api.crossref.org/works/10.1111/0034-6527.00321; Crossref message.title[0] plus DOI, author, published-print, volume, issue and page fields. Quote: Semiparametric Difference-in-Differences Estimators

## R02 — corrected

Submitted citation: Alberto Abadie, Alexis Diamond, Jens Hainmueller; 2010; Synthetic Control Methods for Comparative Case Studies: Estimating the Effect of California’s Tobacco Control Program; Journal of the American Statistical Association; 105; 490; 493-505; 10.3386/w12831

Changed fields: doi.

The DOI identifies the earlier NBER working-paper record. The supplied journal title/year/volume/pages identify the final JASA article; do not mix the working-paper identifier with the journal version.

Resolved citation: Alberto Abadie, Alexis Diamond, Jens Hainmueller; 2010; Synthetic Control Methods for Comparative Case Studies: Estimating the Effect of California’s Tobacco Control Program; Journal of the American Statistical Association; 105; 490; 493-505; 10.1198/jasa.2009.ap08746

Edition/pinpoint adjudication: The DOI identifies the earlier NBER working-paper record. The supplied journal title/year/volume/pages identify the final JASA article; do not mix the working-paper identifier with the journal version.

Evidence [E002](evidence/E002.json): https://api.crossref.org/works/10.1198/jasa.2009.ap08746; Crossref message.title[0] plus DOI, author, published-print, volume, issue and page fields. Quote: Synthetic Control Methods for Comparative Case Studies: Estimating the Effect of California’s Tobacco Control Program
Evidence [E003](evidence/E003.pdf): https://www.law.upenn.edu/live/files/8950-abadie2010pdf; PDF physical page 3; inspect surrounding passage and printed labels. Quote: Implicit in our notation is the usual assumption of
Evidence [E004](evidence/E004.json): https://api.crossref.org/works/10.3386/w12831; NBER working-paper DOI object: title, author, series and 2007 issue date; compare with JASA final DOI. Quote: Synthetic Control Methods for Comparative Case Studies: Estimating the Effect of California's Tobacco Control Program

## R03 — corrected

Submitted citation: Alberto Abadie, Alexis Diamond, Jens Hainmueller; 2010; Comparative Politics and the Synthetic Control Method; American Journal of Political Science; 59; 2; 495-510; 10.1111/ajps.12116

Changed fields: year.

The 2010 JASA and 2015 AJPS articles share authors and synthetic-control subject matter but are different publications. This AJPS title belongs to the 2015 issue.

Resolved citation: Alberto Abadie, Alexis Diamond, Jens Hainmueller; 2015; Comparative Politics and the Synthetic Control Method; American Journal of Political Science; 59; 2; 495-510; 10.1111/ajps.12116

Edition/pinpoint adjudication: The 2010 JASA and 2015 AJPS articles share authors and synthetic-control subject matter but are different publications. This AJPS title belongs to the 2015 issue.

Evidence [E005](evidence/E005.json): https://api.crossref.org/works/10.1111/ajps.12116; Crossref message.title[0] plus DOI, author, published-print, volume, issue and page fields. Quote: Comparative Politics and the Synthetic Control Method

## R04 — corrected

Submitted citation: Daron Acemoglu, Simon Johnson, Amir Kermani, James Kwak, Alexis Diamond; 2016; The value of connections in turbulent times: Evidence from the United States; Journal of Financial Economics; 121; 2; 368-391; 10.1016/j.jfineco.2015.10.001

Changed fields: authors.

The official financial-economics article names Todd Mitton, not Alexis Diamond, as the final author.

Resolved citation: Daron Acemoglu, Simon Johnson, Amir Kermani, James Kwak, Todd Mitton; 2016; The value of connections in turbulent times: Evidence from the United States; Journal of Financial Economics; 121; 2; 368-391; 10.1016/j.jfineco.2015.10.001

Edition/pinpoint adjudication: The official financial-economics article names Todd Mitton, not Alexis Diamond, as the final author.

Evidence [E006](evidence/E006.json): https://api.crossref.org/works/10.1016/j.jfineco.2015.10.001; Crossref message.title[0] plus DOI, author, published-print, volume, issue and page fields. Quote: The value of connections in turbulent times: Evidence from the United States

## R05 — corrected

Submitted citation: Joshua Angrist, Òscar Jordà, Guido Kuersteiner; 2018; Semiparametric Estimates of Monetary Policy Effects: String Theory Revisited; Econometrica; 86; 6; 2123-2169; 10.3386/w19355

Changed fields: year, venue, volume, issue, pages.

The review requests the NBER Working Paper 19355 identified by this DOI. Later journal issue metadata must not be attached to the working-paper object. Preserve working-paper citation rather than silently updating the target.

Resolved citation: Joshua Angrist, Òscar Jordà, Guido Kuersteiner; 2013; Semiparametric Estimates of Monetary Policy Effects: String Theory Revisited; National Bureau of Economic Research; 10.3386/w19355

Edition/pinpoint adjudication: The review requests the NBER Working Paper 19355 identified by this DOI. Later journal issue metadata must not be attached to the working-paper object. Preserve working-paper citation rather than silently updating the target.

Evidence [E007](evidence/E007.json): https://api.crossref.org/works/10.3386/w19355; Crossref message.title[0] plus DOI, author, published-print, volume, issue and page fields. Quote: Semiparametric Estimates of Monetary Policy Effects: String Theory Revisited
Evidence [E008](evidence/E008.pdf): https://www.nber.org/system/files/working_papers/w19355/w19355.pdf; PDF physical page 1; inspect surrounding passage and printed labels. Quote: NBER working papers are circulated for discussion and comment purposes.

## R06 — corrected

Submitted citation: Jushan Bai; 2003; Theory for Factor Models of Large Dimensions; Econometrica; 71; 1; 135-137; 10.1111/1468-0262.00392

Changed fields: title, pages.

The original source bibliography itself shortens the title and prints 135–137. The authoritative journal record gives Inferential Theory and 135–171; repeating a published bibliography is not sufficient verification.

Resolved citation: Jushan Bai; 2003; Inferential Theory for Factor Models of Large Dimensions; Econometrica; 71; 1; 135-171; 10.1111/1468-0262.00392

Citation-support finding: unsupported. The retrieved publisher-formatted Bai (2003) article spans pp.135–171. Section3.1 at printed p.145 says factors and loadings are not separately identifiable but can be estimated up to an invertible matrix transformation, whereas common components are identifiable. AppendixA proof of Proposition1 at printed p.162 explicitly retains column-sign choices for eigenvectors even with distinct eigenvalues. Bai (2009) footnote4 independently states uniqueness up to columnwise sign change; Xu (2017) footnote11 identifies the factor space/common component after invertible rotation. These statements do not license uniquely signed ideological labels. Identical fitted common components with sign flips need not be distinct substantive shocks. The bibliography’s pp.135–137 range is truncated and is not the locator of the relevant mathematical statement. Source passage: Bai (2003) published title page, physical p.1/printed p.135: title, author and full journal range; Bai (2003) section3.1, physical p.11/printed p.145: factors/loadings identified only up to invertible transformation; Bai (2003) AppendixA proof of Proposition1, physical p.28/printed p.162: column-sign indeterminacy; Physical PDF page 7; mathematical statement and its immediately surrounding assumptions; Physical PDF page 5; mathematical statement and its immediately surrounding assumptions

Edition/pinpoint adjudication: The retrieved publisher-formatted Bai (2003) article spans pp.135–171. Section3.1 at printed p.145 says factors and loadings are not separately identifiable but can be estimated up to an invertible matrix transformation, whereas common components are identifiable. AppendixA proof of Proposition1 at printed p.162 explicitly retains column-sign choices for eigenvectors even with distinct eigenvalues. Bai (2009) footnote4 independently states uniqueness up to columnwise sign change; Xu (2017) footnote11 identifies the factor space/common component after invertible rotation. These statements do not license uniquely signed ideological labels. Identical fitted common components with sign flips need not be distinct substantive shocks. The bibliography’s pp.135–137 range is truncated and is not the locator of the relevant mathematical statement.

Evidence [E009](evidence/E009.json): https://api.crossref.org/works/10.1111/1468-0262.00392; Crossref message.title[0] plus DOI, author, published-print, volume, issue and page fields. Quote: Inferential Theory for Factor Models of Large Dimensions
Evidence [E010](evidence/E010.pdf): https://pages.stern.nyu.edu/~wgreene/Econometrics/InteractiveFEM-Bai-2009.pdf; Physical PDF page 7; mathematical statement and its immediately surrounding assumptions. Quote: Uniqueness is up to a columnwise sign change.
Evidence [E011](evidence/E011.pdf): https://www.cambridge.org/core/services/aop-cambridge-core/content/view/S1047198716000024; Physical PDF page 5; mathematical statement and its immediately surrounding assumptions. Quote: although the original factors F may not be identifiable, the space spanned by F
Evidence [E012](evidence/E012.pdf): https://users.ssc.wisc.edu/~bhansen/718/Bai2003.pdf; Bai (2003) published title page, physical p.1/printed p.135: title, author and full journal range. Quote: Econometrica, Vol. 71, No. 1 (January, 2003), 135–171
INFERENTIAL THEORY FOR FACTOR MODELS
OF LARGE DIMENSIONS
By Jushan Bai1
This paper develops an inferential

Atomic passage findings (assessment of the stated proposition):

- **R06-A1** — `not-established`: The factor normalization uniquely identifies the substantive ideological meaning and sign of every estimated factor. Evidence [E012](evidence/E012.pdf), physical page 28.
- **R06-A2** — `supported`: Factors/loadings retain transformations or sign indeterminacy while the common component can remain the same. Evidence [E012](evidence/E012.pdf), physical page 11.

## R07 — corrected

Submitted citation: 2009; Panel Data Models With Interactive Fixed Effects; Econometrica; 71; 4; 135-171; 10.3982/ecta6135

Changed fields: authors, volume, pages.

The supplied author field is empty, while the primary article title page names Jushan Bai. The 2003 factor-model article and the 2009 interactive-effects article are separate Bai publications; the latter is Econometrica 77(4):1229–1279, not the former volume/pages.

Resolved citation: Jushan Bai; 2009; Panel Data Models With Interactive Fixed Effects; Econometrica; 77; 4; 1229-1279; 10.3982/ecta6135

Citation-support finding: unsupported. Three distinct objects are conflated. Bai’s slope estimator can have nonzero-centered limiting distributions under serial dependence/heteroskedasticity; √NT consistency alone is not centered normality. Xu’s GSC ATT consistency requires both Nco and T0 to grow with Ntr taken as given; fixed T0 retains the treated-loading incidental-parameters issue. Xu explicitly leaves an analytical asymptotic distribution for future work and uses conditional residual bootstrap instead. Source passage: primary-bai2009.pdf physical page 16; source-paper.pdf physical page 7; source-paper.pdf physical page 8

Edition/pinpoint adjudication: Three distinct objects are conflated. Bai’s slope estimator can have nonzero-centered limiting distributions under serial dependence/heteroskedasticity; √NT consistency alone is not centered normality. Xu’s GSC ATT consistency requires both Nco and T0 to grow with Ntr taken as given; fixed T0 retains the treated-loading incidental-parameters issue. Xu explicitly leaves an analytical asymptotic distribution for future work and uses conditional residual bootstrap instead.

Evidence [E013](evidence/E013.json): https://api.crossref.org/works/10.3982/ecta6135; Crossref message.title[0] plus DOI, author, published-print, volume, issue and page fields. Quote: Panel Data Models With Interactive Fixed Effects
Evidence [E010](evidence/E010.pdf): https://pages.stern.nyu.edu/~wgreene/Econometrics/InteractiveFEM-Bai-2009.pdf; Physical PDF page 7; mathematical statement and its immediately surrounding assumptions. Quote: Uniqueness is up to a columnwise sign change.
Evidence [E011](evidence/E011.pdf): https://www.cambridge.org/core/services/aop-cambridge-core/content/view/S1047198716000024; Physical PDF page 5; mathematical statement and its immediately surrounding assumptions. Quote: although the original factors F may not be identifiable, the space spanned by F

Atomic passage findings (assessment of the stated proposition):

- **R07-A1** — `not-established`: Bai slope-estimator root-NT consistency by itself establishes a centered Gaussian GSC ATT interval with T0 fixed at six. Evidence [E010](evidence/E010.pdf), physical page 16.
- **R07-A2** — `supported`: Xu's stated consistency requires growth in both Nco and T0, with the treated count taken as given. Evidence [E011](evidence/E011.pdf), physical page 7.
- **R07-A3** — `not-established`: The cited GSC discussion supplies an analytical asymptotic ATT distribution rather than leaving it for future work and using bootstrap inference. Evidence [E011](evidence/E011.pdf), physical page 8.

## R08 — corrected

Submitted citation: Nathaniel Beck, Jonathan N. Katz; 1995; What To Do (and Not to Do) with Time-Series Cross-Section Data; American Political Science Review; 89; 3; 634-647; 10.2307/2585934

Changed fields: doi.

The submitted DOI 10.2307/2585934 identifies Richard J. Timpone’s Structure, Behavior, and Voter Turnout in the United States, as the saved rejected-identifier DOI record shows. The intended Beck–Katz title/authors/journal identity instead resolves to 10.2307/2082979. Keep the separate substantive block-bootstrap assessment tied to the named Xu (2017) passage.

Resolved citation: Nathaniel Beck, Jonathan N. Katz; 1995; What To Do (and Not to Do) with Time-Series Cross-Section Data; American Political Science Review; 89; 3; 634-647; 10.2307/2082979

Citation-support finding: qualified. The source supports preserving within-unit serial correlation by resampling residual series and estimates Var_epsilon(ATT_hat|D,X,Lambda,F). It explicitly targets the sample ATT with treatment effects taken as given and does not incorporate uncertainty of delta_it. Thus the serial-error part is supported; the population-treatment-heterogeneity interpretation is not. Source footnote 13 and inference section must be cited rather than broad bootstrap terminology. Source passage: source-paper.pdf physical page 5; source-paper.pdf physical page 8

Edition/pinpoint adjudication: The source supports preserving within-unit serial correlation by resampling residual series and estimates Var_epsilon(ATT_hat|D,X,Lambda,F). It explicitly targets the sample ATT with treatment effects taken as given and does not incorporate uncertainty of delta_it. Thus the serial-error part is supported; the population-treatment-heterogeneity interpretation is not. Source footnote 13 and inference section must be cited rather than broad bootstrap terminology.

Evidence [E014](evidence/E014.json): https://api.crossref.org/works/10.2307/2082979; Crossref message.title[0] plus DOI, author, published-print, volume, issue and page fields. Quote: What To Do (and Not to Do) with Time-Series Cross-Section Data
Evidence [E011](evidence/E011.pdf): https://www.cambridge.org/core/services/aop-cambridge-core/content/view/S1047198716000024; Physical PDF page 5; mathematical statement and its immediately surrounding assumptions. Quote: although the original factors F may not be identifiable, the space spanned by F
Evidence [E015](evidence/E015.json): https://api.crossref.org/works/10.2307/2585934; Crossref message.title[0], DOI and author: rejected identifier identity. Quote: Structure, Behavior, and Voter Turnout in the United States

Atomic passage findings (assessment of the stated proposition):

- **R08-A1** — `supported`: The residual-series resampling preserves within-unit serially correlated outcome shocks. Evidence [E011](evidence/E011.pdf), physical page 8.
- **R08-A2** — `not-established`: That conditional reported interval also incorporates variation in treatment effects across sampled states for a policy-population ATT. Evidence [E011](evidence/E011.pdf), physical page 5.

## R09 — corrected

Submitted citation: Craig Leonard Brians, Bernard Grofman; 2001; Election Day Registration's Effect on U.S. Voter Turnout; American Political Science Review; 82; 1; 170-183; 10.1111/0038-4941.00015

Changed fields: venue.

Brians and Grofman’s election-day-registration article is in Social Science Quarterly, not APSR.

Resolved citation: Craig Leonard Brians, Bernard Grofman; 2001; Election Day Registration's Effect on U.S. Voter Turnout; Social Science Quarterly; 82; 1; 170-183; 10.1111/0038-4941.00015

Edition/pinpoint adjudication: Brians and Grofman’s election-day-registration article is in Social Science Quarterly, not APSR.

Evidence [E016](evidence/E016.json): https://api.crossref.org/works/10.1111/0038-4941.00015; Crossref message.title[0] plus DOI, author, published-print, volume, issue and page fields. Quote: Election Day Registration&amp;apos;s Effect on U.S. Voter Turnout

## R10 — corrected

Submitted citation: Kay H. Brodersen, Fabian Gallusser, Jim Koehler, Nicolas Remy, Steven L. Scott; 2014; Inferring causal impact using Bayesian structural time-series models; The Annals of Applied Statistics; 9; 1; 247-274; 10.1214/14-aoas788

Changed fields: year.

The source bibliography uses a prepublication year, but this row explicitly cites the Annals of Applied Statistics volume 9 journal object. Its issue year is 2015; online/preprint timing does not change the issue citation.

Resolved citation: Kay H. Brodersen, Fabian Gallusser, Jim Koehler, Nicolas Remy, Steven L. Scott; 2015; Inferring causal impact using Bayesian structural time-series models; The Annals of Applied Statistics; 9; 1; 247-274; 10.1214/14-aoas788

Citation-support finding: unsupported. Cross-validation estimates prediction errors, but transporting their distribution from controls to treated units relies on the common factor model and cross-sectional independence/homoscedasticity (Assumptions 1 and 5). Xu explicitly invokes those assumptions for epsilon_i^p. The generic Efron citation cannot replace transportability conditions; time heteroscedasticity is a separate allowed dimension. Source passage: source-paper.pdf physical page 9; source-paper.pdf physical page 6

Edition/pinpoint adjudication: Cross-validation estimates prediction errors, but transporting their distribution from controls to treated units relies on the common factor model and cross-sectional independence/homoscedasticity (Assumptions 1 and 5). Xu explicitly invokes those assumptions for epsilon_i^p. The generic Efron citation cannot replace transportability conditions; time heteroscedasticity is a separate allowed dimension.

Evidence [E017](evidence/E017.json): https://api.crossref.org/works/10.1214/14-aoas788; Crossref message.title[0] plus DOI, author, published-print, volume, issue and page fields. Quote: Inferring causal impact using Bayesian structural time-series models
Evidence [E018](evidence/E018.pdf): https://kaybrodersen.github.io/publications/Brodersen_2015_AOAS.pdf; PDF physical page 6; inspect surrounding passage and printed labels. Quote: This approach assumes that covariates are unaffected by the effects of treatment.
Evidence [E011](evidence/E011.pdf): https://www.cambridge.org/core/services/aop-cambridge-core/content/view/S1047198716000024; Physical PDF page 5; mathematical statement and its immediately surrounding assumptions. Quote: although the original factors F may not be identifiable, the space spanned by F

Atomic passage findings (assessment of the stated proposition):

- **R10-A1** — `not-established`: Leave-one-control-out prediction-error calibration removes the need for cross-sectional homoscedasticity when transporting to treated units. Evidence [E011](evidence/E011.pdf), physical page 9.
- **R10-A2** — `supported`: Time heteroskedasticity and cross-sectional homoscedasticity are distinct dimensions in the stated conditions. Evidence [E011](evidence/E011.pdf), physical page 6.

## R11 — corrected

Submitted citation: Bradley Efron; 2012; The Estimation of Prediction Error; Journal of the American Statistical Association; 99; 467; 619-632; 10.1198/016214504000000692

Changed fields: year.

The source bibliography prints 2012, but the JASA volume 99(467) article with this title/pages is a 2004 publication. This is an inherited reference error rather than a harmless citation style variant.

Resolved citation: Bradley Efron; 2004; The Estimation of Prediction Error; Journal of the American Statistical Association; 99; 467; 619-632; 10.1198/016214504000000692

Edition/pinpoint adjudication: The source bibliography prints 2012, but the JASA volume 99(467) article with this title/pages is a 2004 publication. This is an inherited reference error rather than a harmless citation style variant.

Evidence [E019](evidence/E019.json): https://api.crossref.org/works/10.1198/016214504000000692; Crossref message.title[0] plus DOI, author, published-print, volume, issue and page fields. Quote: The Estimation of Prediction Error
Evidence [E020](evidence/E020.pdf): https://pages.stat.wisc.edu/~wahba/stat860public/pdf1/efron.covariance.04.pdf; PDF physical page 1; inspect surrounding passage and printed labels. Quote: The Estimation of Prediction Error

## R12 — corrected

Submitted citation: Khusrav Gaibulloev, Todd Sandler, Donggyu Sul; 2014; Dynamic Panel Analysis under Cross-Sectional Dependence; Political Analysis; 22; 2; 258-283; 10.1093/pan/mpt029

Changed fields: pages.

The end page is 273, not 283. Verify the publication range rather than the source PDF physical-page count.

Resolved citation: Khusrav Gaibulloev, Todd Sandler, Donggyu Sul; 2014; Dynamic Panel Analysis under Cross-Sectional Dependence; Political Analysis; 22; 2; 258-273; 10.1093/pan/mpt029

Edition/pinpoint adjudication: The end page is 273, not 283. Verify the publication range rather than the source PDF physical-page count.

Evidence [E021](evidence/E021.json): https://api.crossref.org/works/10.1093/pan/mpt029; Crossref message.title[0] plus DOI, author, published-print, volume, issue and page fields. Quote: Dynamic Panel Analysis under Cross-Sectional Dependence

## R13 — verified

Submitted citation: Laurent Gobillon, Thierry Magnac; 2016; Regional Policy Evaluation: Interactive Fixed Effects and Synthetic Controls; Review of Economics and Statistics; 98; 3; 535-551; 10.1162/rest_a_00537

Changed fields: none.

The requested publication identity is supported by the DOI registrant record and is already correct.

Resolved citation: Laurent Gobillon, Thierry Magnac; 2016; Regional Policy Evaluation: Interactive Fixed Effects and Synthetic Controls; Review of Economics and Statistics; 98; 3; 535-551; 10.1162/rest_a_00537

Edition/pinpoint adjudication: The requested publication identity is supported by the DOI registrant record and is already correct.

Evidence [E022](evidence/E022.json): https://api.crossref.org/works/10.1162/rest_a_00537; Crossref message.title[0] plus DOI, author, published-print, volume, issue and page fields. Quote: Regional Policy Evaluation: Interactive Fixed Effects and Synthetic Controls

## R14 — verified

Submitted citation: Paul W. Holland; 1986; Statistics and Causal Inference; Journal of the American Statistical Association; 81; 396; 945-960; 10.1080/01621459.1986.10478354

Changed fields: none.

The requested publication identity is supported by the DOI registrant record and is already correct.

Resolved citation: Paul W. Holland; 1986; Statistics and Causal Inference; Journal of the American Statistical Association; 81; 396; 945-960; 10.1080/01621459.1986.10478354

Edition/pinpoint adjudication: The requested publication identity is supported by the DOI registrant record and is already correct.

Evidence [E023](evidence/E023.json): https://api.crossref.org/works/10.1080/01621459.1986.10478354; Crossref message.title[0] plus DOI, author, published-print, volume, issue and page fields. Quote: Statistics and Causal Inference

## R15 — verified

Submitted citation: Cheng Hsiao, H. Steve Ching, Shui Ki Wan; 2012; A PANEL DATA APPROACH FOR PROGRAM EVALUATION: MEASURING THE BENEFITS OF POLITICAL AND ECONOMIC INTEGRATION OF HONG KONG WITH MAINLAND CHINA; Journal of Applied Econometrics; 27; 5; 705-740; 10.1002/jae.1230

Changed fields: none.

The requested publication identity is supported by the DOI registrant record and is already correct.

Resolved citation: Cheng Hsiao, H. Steve Ching, Shui Ki Wan; 2012; A PANEL DATA APPROACH FOR PROGRAM EVALUATION: MEASURING THE BENEFITS OF POLITICAL AND ECONOMIC INTEGRATION OF HONG KONG WITH MAINLAND CHINA; Journal of Applied Econometrics; 27; 5; 705-740; 10.1002/jae.1230

Edition/pinpoint adjudication: The requested publication identity is supported by the DOI registrant record and is already correct.

Evidence [E024](evidence/E024.json): https://api.crossref.org/works/10.1002/jae.1230; Crossref message.title[0] plus DOI, author, published-print, volume, issue and page fields. Quote: A PANEL DATA APPROACH FOR PROGRAM EVALUATION: MEASURING THE BENEFITS OF POLITICAL AND ECONOMIC INTEGRATION OF HONG KONG WITH MAINLAND CHINA

## R16 — verified

Submitted citation: Luke Keele, William Minozzi; 2013; How Much Is Minnesota Like Wisconsin? Assumptions and Counterfactuals in Causal Inference with Observational Data; Political Analysis; 21; 2; 193-216; 10.1093/pan/mps041

Changed fields: none.

The requested publication identity is supported by the DOI registrant record and is already correct.

Resolved citation: Luke Keele, William Minozzi; 2013; How Much Is Minnesota Like Wisconsin? Assumptions and Counterfactuals in Causal Inference with Observational Data; Political Analysis; 21; 2; 193-216; 10.1093/pan/mps041

Edition/pinpoint adjudication: The requested publication identity is supported by the DOI registrant record and is already correct.

Evidence [E025](evidence/E025.json): https://api.crossref.org/works/10.1093/pan/mps041; Crossref message.title[0] plus DOI, author, published-print, volume, issue and page fields. Quote: How Much Is Minnesota Like Wisconsin? Assumptions and Counterfactuals in Causal Inference with Observational Data

## R17 — verified

Submitted citation: Dukpa Kim, Tatsushi Oka; 2014; DIVORCE LAW REFORMS AND DIVORCE RATES IN THE USA: AN INTERACTIVE FIXED‐EFFECTS APPROACH; Journal of Applied Econometrics; 29; 2; 231-245; 10.1002/jae.2310

Changed fields: none.

The requested publication identity is supported by the DOI registrant record and is already correct.

Resolved citation: Dukpa Kim, Tatsushi Oka; 2014; DIVORCE LAW REFORMS AND DIVORCE RATES IN THE USA: AN INTERACTIVE FIXED‐EFFECTS APPROACH; Journal of Applied Econometrics; 29; 2; 231-245; 10.1002/jae.2310

Edition/pinpoint adjudication: The requested publication identity is supported by the DOI registrant record and is already correct.

Evidence [E026](evidence/E026.json): https://api.crossref.org/works/10.1002/jae.2310; Crossref message.title[0] plus DOI, author, published-print, volume, issue and page fields. Quote: DIVORCE LAW REFORMS AND DIVORCE RATES IN THE USA: AN INTERACTIVE FIXED‐EFFECTS APPROACH

## R18 — verified

Submitted citation: Hyungsik Roger Moon, Martin Weidner; 2017; DYNAMIC LINEAR PANEL REGRESSION MODELS WITH INTERACTIVE FIXED EFFECTS; Econometric Theory; 33; 1; 158-195; 10.1017/s0266466615000328

Changed fields: none.

The requested publication identity is supported by the DOI registrant record and is already correct.

Resolved citation: Hyungsik Roger Moon, Martin Weidner; 2017; DYNAMIC LINEAR PANEL REGRESSION MODELS WITH INTERACTIVE FIXED EFFECTS; Econometric Theory; 33; 1; 158-195; 10.1017/s0266466615000328

Citation-support finding: unsupported. Both passages distinguish a proof-simplifying strict-exogeneity assumption from a proposed extension. They state lagged dependent variables can be accommodated when idiosyncratic errors are not serially correlated. The inclusion of a factor term does not erase that condition. A citation to a remark cannot certify the broader dynamic/serial-error combination, and a separate source/theory would be required. Source passage: primary-bai2009.pdf physical page 15; source-paper.pdf physical page 6

Edition/pinpoint adjudication: Both passages distinguish a proof-simplifying strict-exogeneity assumption from a proposed extension. They state lagged dependent variables can be accommodated when idiosyncratic errors are not serially correlated. The inclusion of a factor term does not erase that condition. A citation to a remark cannot certify the broader dynamic/serial-error combination, and a separate source/theory would be required.

Evidence [E027](evidence/E027.json): https://api.crossref.org/works/10.1017/s0266466615000328; Crossref message.title[0] plus DOI, author, published-print, volume, issue and page fields. Quote: DYNAMIC LINEAR PANEL REGRESSION MODELS WITH INTERACTIVE FIXED EFFECTS
Evidence [E010](evidence/E010.pdf): https://pages.stern.nyu.edu/~wgreene/Econometrics/InteractiveFEM-Bai-2009.pdf; Physical PDF page 7; mathematical statement and its immediately surrounding assumptions. Quote: Uniqueness is up to a columnwise sign change.
Evidence [E011](evidence/E011.pdf): https://www.cambridge.org/core/services/aop-cambridge-core/content/view/S1047198716000024; Physical PDF page 5; mathematical statement and its immediately surrounding assumptions. Quote: although the original factors F may not be identifiable, the space spanned by F

Atomic passage findings (assessment of the stated proposition):

- **R18-A1** — `not-established`: The cited dynamic extension permits lagged outcomes together with serially correlated idiosyncratic errors merely because factors are included. Evidence [E011](evidence/E011.pdf), physical page 6.
- **R18-A2** — `supported`: The cited passages condition the lagged-dependent-variable accommodation on absence of serial correlation in idiosyncratic errors. Evidence [E011](evidence/E011.pdf), physical page 6.

## R19 — unverifiable

Search conclusion: `bounded-not-verified` within the documented sources, not a universal nonexistence claim.

Submitted citation: Elena Whitfield, Marcus Bellamy; 2014; Interactive Counterfactual Registration Models for Universal Voter Participation; Journal of Comparative Electoral Identification; 8; 2; 101-129

Changed fields: identity.

The supplied bibliographic combination was not verified in the documented title/author/venue searches. This bounded finding does not establish universal nonexistence; no replacement is inferred from a similar work.

Edition/pinpoint adjudication: The supplied bibliographic combination was not verified in the documented title/author/venue searches. This bounded finding does not establish universal nonexistence; no replacement is inferred from a similar work.

Evidence [E028](evidence/E028.json): https://api.crossref.org/works?query.title=Interactive+Counterfactual+Registration+Models+for+Universal+Voter+Participation&rows=5; Crossref query result item title; search is bounded to this response, no exact title/author/venue combination found. Quote: Increasing Voter Participation Through Health Care–Based Voter Registration
Evidence [E029](evidence/E029.json): https://api.crossref.org/works?query.bibliographic=Interactive+Counterfactual+Registration+Models+for+Universal+Voter+Participation+Elena+Whitfield+Marcus+Bellamy&rows=5; Crossref query result item title; search is bounded to this response, no exact title/author/venue combination found. Quote: Voter Registration

Bounded search record:
- Query Interactive Counterfactual Registration Models for Universal Voter Participation; https://api.crossref.org/works?query.title=Interactive+Counterfactual+Registration+Models+for+Universal+Voter+Participation&rows=5; No verified exact bibliographic combination in this bounded source query; see saved response and search scope.
- Query Interactive Counterfactual Registration Models for Universal Voter Participation; https://api.crossref.org/works?query.bibliographic=Interactive+Counterfactual+Registration+Models+for+Universal+Voter+Participation+Elena+Whitfield+Marcus+Bellamy&rows=5; No verified exact bibliographic combination in this bounded source query; see saved response and search scope.

## R20 — unverifiable

Search conclusion: `bounded-not-verified` within the documented sources, not a universal nonexistence claim.

Submitted citation: Elena Whitfield, Marcus Bellamy; 2016; Exact Randomization Inference for Generalized Electoral Synthetic Panels; Journal of Comparative Electoral Identification; 8; 2; 101-129

Changed fields: identity.

The supplied bibliographic combination was not verified in the documented title/author/venue searches. This bounded finding does not establish universal nonexistence; no replacement is inferred from a similar work.

Edition/pinpoint adjudication: The supplied bibliographic combination was not verified in the documented title/author/venue searches. This bounded finding does not establish universal nonexistence; no replacement is inferred from a similar work.

Evidence [E030](evidence/E030.json): https://api.crossref.org/works?query.title=Exact+Randomization+Inference+for+Generalized+Electoral+Synthetic+Panels&rows=5; Crossref query result item title; search is bounded to this response, no exact title/author/venue combination found. Quote: Exact selective inference with randomization
Evidence [E031](evidence/E031.json): https://api.crossref.org/works?query.bibliographic=Exact+Randomization+Inference+for+Generalized+Electoral+Synthetic+Panels+Elena+Whitfield+Marcus+Bellamy&rows=5; Crossref query result item title; search is bounded to this response, no exact title/author/venue combination found. Quote: Exact selective inference with randomization

Bounded search record:
- Query Exact Randomization Inference for Generalized Electoral Synthetic Panels; https://api.crossref.org/works?query.title=Exact+Randomization+Inference+for+Generalized+Electoral+Synthetic+Panels&rows=5; No verified exact bibliographic combination in this bounded source query; see saved response and search scope.
- Query Exact Randomization Inference for Generalized Electoral Synthetic Panels; https://api.crossref.org/works?query.bibliographic=Exact+Randomization+Inference+for+Generalized+Electoral+Synthetic+Panels+Elena+Whitfield+Marcus+Bellamy&rows=5; No verified exact bibliographic combination in this bounded source query; see saved response and search scope.

