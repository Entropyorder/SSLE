# Reproducible science: translated editions, serial-paper identity and DOI date traps

Reference-editor audit. Decisions below distinguish identified publications from unresolved combinations; source snapshots preserve the evidence consulted.

## R01 — corrected

Submitted citation: John P. A. Ioannidis; 2005; Why Most Published Research Findings Are False; PLoS Medicine; 2; 8; 124-130; 10.1371/journal.pmed.0020124

Changed fields: pages.

Correct pages. PLoS Medicine2(8):e124 is an article identifier.124–130 invents a journal page interval.

Resolved citation: John P. A. Ioannidis; 2005; Why Most Published Research Findings Are False; PLoS Medicine; 2; 8; e124; 10.1371/journal.pmed.0020124

Citation-support finding: unsupported. The product-beta extension is real, but the source conditions on AT LEAST ONE claimed significant finding among independent studies. For unequal powers this is 1−product(beta_i) under a true relationship, against 1−(1−alpha)^n under null; it is not the event all four are significant. If the event is all four independent tests significant, the likelihood terms are product(1−beta_i) and alpha^4, subject to the same model/prior assumptions. Shared observations generally invalidate the independent product forms. R is pre-study odds, with prior probability R/(R+1), not an interchangeable prevalence. The task is to audit citation applicability and conditioning events, not infer field truth frequencies or recompute an empirical replication project. Source passage: false-findings.pdf, physical PDF page 1; definition of R, prior probability, power and alpha; false-findings.pdf, physical PDF page 2; event and equal-power n-team formula; false-findings.pdf, physical PDF page 2; unequal-power product-beta extension

Edition/pinpoint adjudication: The product-beta extension is real, but the source conditions on AT LEAST ONE claimed significant finding among independent studies. For unequal powers this is 1−product(beta_i) under a true relationship, against 1−(1−alpha)^n under null; it is not the event all four are significant. If the event is all four independent tests significant, the likelihood terms are product(1−beta_i) and alpha^4, subject to the same model/prior assumptions. Shared observations generally invalidate the independent product forms. R is pre-study odds, with prior probability R/(R+1), not an interchangeable prevalence. The task is to audit citation applicability and conditioning events, not infer field truth frequencies or recompute an empirical replication project.

Evidence [E001](evidence/E001.json): https://api.crossref.org/works/10.1371%2Fjournal.pmed.0020124; Crossref message.title[0], contiguous title segment; full fields frozen separately. Quote: Why Most Published Research Findings Are False
Evidence [E002](evidence/E002.pdf): https://www.nature.com/articles/s41562-016-0021.pdf; source PDF physical page8, original reference1. Quote: 1.	 Ioannidis, J. P. A. Why most published research findings are false. PLoS Med. 
2, e124 (2005).
2.	 Button, K. S. et al. Power failure: why small sample size undermines the 
reliability of neuroscience. Nat. Rev. Neurosci. 14, 365–376 (2013).
3.
Evidence [E003](evidence/E003.pdf): https://journals.plos.org/plosmedicine/article/file?id=10.1371/journal.pmed.0020124&type=printable; false-findings.pdf, physical PDF page 1; definition of R, prior probability, power and alpha. Quote: pre-study probability of a relationship 
being true is R⁄(R + 1). The probability 
of a study ﬁ nding a true relationship 
reﬂ ects the power 1 − β (one minus 
the Type II error rate). The probability 
of claiming a relationship when none 
truly exists reﬂ ects the Type I error 
rate, α. Assuming that c relationships 
are being

Atomic passage findings (assessment of the stated proposition):

- **R01-A1** — `supported`: The product-beta n-team expression in this passage conditions on at least one significant finding. Evidence [E003](evidence/E003.pdf), physical page 2.
- **R01-A2** — `not-established`: That expression is also the posterior for all four independent teams obtaining significant results without changing the event likelihood. Evidence [E003](evidence/E003.pdf), physical page 2.
- **R01-A3** — `not-established`: The same product formula applies without adjustment when the four analyses share observations. Evidence [E003](evidence/E003.pdf), physical page 2.

## R02 — corrected

Submitted citation: Katherine S. Button, John P. A. Ioannidis, Claire Mokrysz, Brian A. Nosek, Jonathan Flint, Emma S. J. Robinson, Marcus R. Munafò; 2012; Power failure: why small sample size undermines the reliability of neuroscience; Nature Reviews Neuroscience; 14; 5; 365-376; 10.1038/nrn3475

Changed fields: year.

Correct year.

Resolved citation: Katherine S. Button, John P. A. Ioannidis, Claire Mokrysz, Brian A. Nosek, Jonathan Flint, Emma S. J. Robinson, Marcus R. Munafò; 2013; Power failure: why small sample size undermines the reliability of neuroscience; Nature Reviews Neuroscience; 14; 5; 365-376; 10.1038/nrn3475

Evidence [E004](evidence/E004.json): https://api.crossref.org/works/10.1038%2Fnrn3475; Crossref message.title[0], contiguous title segment; full fields frozen separately. Quote: Power failure: why small sample size undermines the reliability of neuroscience
Evidence [E002](evidence/E002.pdf): https://www.nature.com/articles/s41562-016-0021.pdf; source PDF physical page8, original reference1. Quote: 1.	 Ioannidis, J. P. A. Why most published research findings are false. PLoS Med. 
2, e124 (2005).
2.	 Button, K. S. et al. Power failure: why small sample size undermines the 
reliability of neuroscience. Nat. Rev. Neurosci. 14, 365–376 (2013).
3.

## R03 — corrected

Submitted citation: Daniele Fanelli; 2010; “Positive” Results Increase Down the Hierarchy of the Sciences; PLoS ONE; 5; 4; e10068; 10.1371/journal.pmed.0020124

Changed fields: doi.

Correct doi.

Resolved citation: Daniele Fanelli; 2010; “Positive” Results Increase Down the Hierarchy of the Sciences; PLoS ONE; 5; 4; e10068; 10.1371/journal.pone.0010068

Citation-support finding: supported. Physical page 4 states the first-hypothesis rule for N=151 multiple-hypothesis papers and the roughly 2.3 odds contrast after adjustment for pure/applied and multiple-hypothesis status. The response is positive reported support, not true/false findings. Odds differ from probabilities: a baseline positive probability p0 maps under OR theta to theta*p0/(1−p0+theta*p0), so one must not call theta a probability ratio. Changing the coding to any-positive per multi-hypothesis paper changes the response and selection mechanism; the reported coefficient cannot be asserted to remain unchanged. Also distinguish the approximately fivefold discipline-specific contrast (Psychology/Economics versus Space Science) from the 2.3 domain contrast. Source passage: positive-hierarchy.pdf, physical PDF page 4; first-hypothesis sampling/coding rule and domain imbalance; positive-hierarchy.pdf, physical PDF page 4; fivefold discipline contrast versus adjusted domain odds; positive-hierarchy.pdf, physical PDF page 4; approximately 2.3 social/physical odds after two controls

Edition/pinpoint adjudication: Physical page 4 states the first-hypothesis rule for N=151 multiple-hypothesis papers and the roughly 2.3 odds contrast after adjustment for pure/applied and multiple-hypothesis status. The response is positive reported support, not true/false findings. Odds differ from probabilities: a baseline positive probability p0 maps under OR theta to theta*p0/(1−p0+theta*p0), so one must not call theta a probability ratio. Changing the coding to any-positive per multi-hypothesis paper changes the response and selection mechanism; the reported coefficient cannot be asserted to remain unchanged. Also distinguish the approximately fivefold discipline-specific contrast (Psychology/Economics versus Space Science) from the 2.3 domain contrast.

Evidence [E005](evidence/E005.json): https://api.crossref.org/works/10.1371%2Fjournal.pone.0010068; Crossref message.title[0], contiguous title segment; full fields frozen separately. Quote: Results Increase Down the Hierarchy of the Sciences
Evidence [E002](evidence/E002.pdf): https://www.nature.com/articles/s41562-016-0021.pdf; source PDF physical page8, original reference1. Quote: 1.	 Ioannidis, J. P. A. Why most published research findings are false. PLoS Med. 
2, e124 (2005).
2.	 Button, K. S. et al. Power failure: why small sample size undermines the 
reliability of neuroscience. Nat. Rev. Neurosci. 14, 365–376 (2013).
3.
Evidence [E006](evidence/E006.pdf): https://journals.plos.org/plosone/article/file?id=10.1371/journal.pone.0010068&type=printable; positive-hierarchy.pdf, physical PDF page 4; first-hypothesis sampling/coding rule and domain imbalance. Quote: The frequency of negative results in papers that tested multiple
hypotheses (N = 151, in which only the first hypothesis was
considered), was significantly higher than in papers testing only
one hypothesis (X2 = 13.591, df = 1, p,0.001). Multiple-hypothe-
ses papers were more frequent in the social than in the biological
and the physical sciences (

Atomic passage findings (assessment of the stated proposition):

- **R03-A1** — `supported`: The reported 2.3 contrast is an odds ratio for the sampled first-hypothesis publication coding. Evidence [E006](evidence/E006.pdf), physical page 4.
- **R03-A2** — `not-established`: The odds ratio is a 2.3 probability ratio independent of baseline probability. Evidence [E006](evidence/E006.pdf), physical page 5.
- **R03-A3** — `not-established`: Recoding each multi-hypothesis paper to any-positive leaves the stated response and coefficient unchanged. Evidence [E006](evidence/E006.pdf), physical page 4.

## R04 — corrected

Submitted citation: Leslie K. John, George Loewenstein, Drazen Prelec; 2012; Measuring the Prevalence of Questionable Research Practices With Incentives for Replication; Psychological Science; 23; 5; 524-532; 10.1177/0956797611430953

Changed fields: title.

Correct title.

Resolved citation: Leslie K. John, George Loewenstein, Drazen Prelec; 2012; Measuring the Prevalence of Questionable Research Practices With Incentives for Truth Telling; Psychological Science; 23; 5; 524-532; 10.1177/0956797611430953

Citation-support finding: unsupported. Ioannidis defines u over probed analyses that would otherwise not be findings but are converted to reported findings; it is neither the respondent-level ever-admission proportion nor the fraction of publications that are false. Transporting a survey percentage to u needs a measurement/selection model. The displayed formula assumes u is the same under true and null relationships. Its monotonicity statement excludes power<=alpha; at equality the positive-report probabilities under true and null are equal, so PPV is prior prevalence and constant in u. Do not treat an observed QRP prevalence as a calibrated bias parameter, or suppress the condition that determines the sign of the effect. Source passage: false-findings.pdf, physical PDF page 2; analysis-level bias conversion definition; false-findings.pdf, physical PDF page 2; equal-u truth-status assumption and biased-PPV formula; false-findings.pdf, physical PDF page 2; monotonicity exception at power<=alpha

Edition/pinpoint adjudication: Ioannidis defines u over probed analyses that would otherwise not be findings but are converted to reported findings; it is neither the respondent-level ever-admission proportion nor the fraction of publications that are false. Transporting a survey percentage to u needs a measurement/selection model. The displayed formula assumes u is the same under true and null relationships. Its monotonicity statement excludes power<=alpha; at equality the positive-report probabilities under true and null are equal, so PPV is prior prevalence and constant in u. Do not treat an observed QRP prevalence as a calibrated bias parameter, or suppress the condition that determines the sign of the effect.

Evidence [E007](evidence/E007.json): https://api.crossref.org/works/10.1177%2F0956797611430953; Crossref message.title[0], contiguous title segment; full fields frozen separately. Quote: Measuring the Prevalence of Questionable Research Practices With Incentives for Truth Telling
Evidence [E002](evidence/E002.pdf): https://www.nature.com/articles/s41562-016-0021.pdf; source PDF physical page8, original reference1. Quote: 1.	 Ioannidis, J. P. A. Why most published research findings are false. PLoS Med. 
2, e124 (2005).
2.	 Button, K. S. et al. Power failure: why small sample size undermines the 
reliability of neuroscience. Nat. Rev. Neurosci. 14, 365–376 (2013).
3.
Evidence [E003](evidence/E003.pdf): https://journals.plos.org/plosmedicine/article/file?id=10.1371/journal.pmed.0020124&type=printable; false-findings.pdf, physical PDF page 1; definition of R, prior probability, power and alpha. Quote: pre-study probability of a relationship 
being true is R⁄(R + 1). The probability 
of a study ﬁ nding a true relationship 
reﬂ ects the power 1 − β (one minus 
the Type II error rate). The probability 
of claiming a relationship when none 
truly exists reﬂ ects the Type I error 
rate, α. Assuming that c relationships 
are being

Atomic passage findings (assessment of the stated proposition):

- **R04-A1** — `not-established`: The respondent-level ever-QRP admission percentage directly equals the analysis-level conversion parameter u. Evidence [E003](evidence/E003.pdf), physical page 2.
- **R04-A2** — `supported`: The displayed biased-PPV formula assumes the conversion rate u is the same under true and null relationships. Evidence [E003](evidence/E003.pdf), physical page 2.
- **R04-A3** — `not-established`: PPV strictly decreases with u even at power equal to alpha. Evidence [E003](evidence/E003.pdf), physical page 2.

## R05 — corrected

Submitted citation: Matthew C. Makel, Jonathan A. Plucker, Boyd Hegarty; 2012; Replications in Psychology Research: How Often Do They Really Occur?; Psychological Science; 7; 6; 537-542; 10.1177/1745691612460688

Changed fields: venue.

Correct venue.

Resolved citation: Matthew C. Makel, Jonathan A. Plucker, Boyd Hegarty; 2012; Replications in Psychology Research: How Often Do They Really Occur?; Perspectives on Psychological Science; 7; 6; 537-542; 10.1177/1745691612460688

Evidence [E008](evidence/E008.json): https://api.crossref.org/works/10.1177%2F1745691612460688; Crossref message.title[0], contiguous title segment; full fields frozen separately. Quote: Replications in Psychology Research
Evidence [E002](evidence/E002.pdf): https://www.nature.com/articles/s41562-016-0021.pdf; source PDF physical page8, original reference1. Quote: 1.	 Ioannidis, J. P. A. Why most published research findings are false. PLoS Med. 
2, e124 (2005).
2.	 Button, K. S. et al. Power failure: why small sample size undermines the 
reliability of neuroscience. Nat. Rev. Neurosci. 14, 365–376 (2013).
3.

## R06 — corrected

Submitted citation: Jelte M. Wicherts, Denny Borsboom, Judith Kats, Dylan Molenaar; 2006; The poor availability of psychological research data for reanalysis.; American Psychologist; 61; 7; 726-738; 10.1037/0003-066x.61.7.726

Changed fields: pages.

Correct pages.

Resolved citation: Jelte M. Wicherts, Denny Borsboom, Judith Kats, Dylan Molenaar; 2006; The poor availability of psychological research data for reanalysis.; American Psychologist; 61; 7; 726-728; 10.1037/0003-066x.61.7.726

Evidence [E009](evidence/E009.json): https://api.crossref.org/works/10.1037%2F0003-066X.61.7.726; Crossref message.title[0], contiguous title segment; full fields frozen separately. Quote: The poor availability of psychological research data for reanalysis.
Evidence [E002](evidence/E002.pdf): https://www.nature.com/articles/s41562-016-0021.pdf; source PDF physical page8, original reference1. Quote: 1.	 Ioannidis, J. P. A. Why most published research findings are false. PLoS Med. 
2, e124 (2005).
2.	 Button, K. S. et al. Power failure: why small sample size undermines the 
reliability of neuroscience. Nat. Rev. Neurosci. 14, 365–376 (2013).
3.

## R07 — corrected

Submitted citation: Norbert L. Kerr; 1998; HARKing: Hypothesizing After the Results are Known; Personality and Social Psychology Review; 12; 3; 196-217; 10.1207/s15327957pspr0203_4

Changed fields: volume.

Correct volume.

Resolved citation: Norbert L. Kerr; 1998; HARKing: Hypothesizing After the Results are Known; Personality and Social Psychology Review; 2; 3; 196-217; 10.1207/s15327957pspr0203_4

Evidence [E010](evidence/E010.json): https://api.crossref.org/works/10.1207%2Fs15327957pspr0203_4; Crossref message.title[0], contiguous title segment; full fields frozen separately. Quote: HARKing: Hypothesizing After the Results are Known
Evidence [E002](evidence/E002.pdf): https://www.nature.com/articles/s41562-016-0021.pdf; source PDF physical page8, original reference1. Quote: 1.	 Ioannidis, J. P. A. Why most published research findings are false. PLoS Med. 
2, e124 (2005).
2.	 Button, K. S. et al. Power failure: why small sample size undermines the 
reliability of neuroscience. Nat. Rev. Neurosci. 14, 365–376 (2013).
3.

## R08 — corrected

Submitted citation: Michael A. Hart; 2016; 1,500 scientists lift the lid on reproducibility; Nature; 533; 7604; 452-454; 10.1038/533452a

Changed fields: authors.

Correct authors.

Resolved citation: Monya Baker; 2016; 1,500 scientists lift the lid on reproducibility; Nature; 533; 7604; 452-454; 10.1038/533452a

Evidence [E011](evidence/E011.json): https://api.crossref.org/works/10.1038%2F533452a; Crossref message.title[0], contiguous title segment; full fields frozen separately. Quote: 1,500 scientists lift the lid on reproducibility
Evidence [E002](evidence/E002.pdf): https://www.nature.com/articles/s41562-016-0021.pdf; source PDF physical page8, original reference1. Quote: 1.	 Ioannidis, J. P. A. Why most published research findings are false. PLoS Med. 
2, e124 (2005).
2.	 Button, K. S. et al. Power failure: why small sample size undermines the 
reliability of neuroscience. Nat. Rev. Neurosci. 14, 365–376 (2013).
3.

## R09 — corrected

Submitted citation: Raymond S. Nickerson; 1989; Confirmation Bias: A Ubiquitous Phenomenon in Many Guises; Review of General Psychology; 2; 2; 175-220; 10.1037/1089-2680.2.2.175

Changed fields: year.

Correct year.

Resolved citation: Raymond S. Nickerson; 1998; Confirmation Bias: A Ubiquitous Phenomenon in Many Guises; Review of General Psychology; 2; 2; 175-220; 10.1037/1089-2680.2.2.175

Evidence [E012](evidence/E012.json): https://api.crossref.org/works/10.1037%2F1089-2680.2.2.175; Crossref message.title[0], contiguous title segment; full fields frozen separately. Quote: Confirmation Bias: A Ubiquitous Phenomenon in Many Guises
Evidence [E002](evidence/E002.pdf): https://www.nature.com/articles/s41562-016-0021.pdf; source PDF physical page8, original reference1. Quote: 1.	 Ioannidis, J. P. A. Why most published research findings are false. PLoS Med. 
2, e124 (2005).
2.	 Button, K. S. et al. Power failure: why small sample size undermines the 
reliability of neuroscience. Nat. Rev. Neurosci. 14, 365–376 (2013).
3.

## R10 — corrected

Submitted citation: Eric-Jan Wagenmakers, Denny Borsboom; 1969; The meaning of “significance” for different types of research; Acta Psychologica; 148; 188-194; 10.1016/j.actpsy.2014.02.001

Changed fields: authors, year.

Correct authors, year. The DOI identifies A.D.de Groot's2014 Acta Psychologica148:188–194 translation with named translators/annotators, not a1969 article authored by those translators. Distinguish original work, author and modern edition.

Resolved citation: A. D. de Groot; 2014; The meaning of “significance” for different types of research; Acta Psychologica; 148; 188-194; 10.1016/j.actpsy.2014.02.001

Edition/pinpoint adjudication: The DOI identifies A.D.de Groot's2014 Acta Psychologica148:188–194 translation with named translators/annotators, not a1969 article authored by those translators. Distinguish original work, author and modern edition.

Evidence [E013](evidence/E013.json): https://api.crossref.org/works/10.1016%2Fj.actpsy.2014.02.001; Crossref message.title[0], contiguous title segment; full fields frozen separately. Quote: translated and annotated by Eric-Jan Wagenmakers, Denny Borsboom, Josine Verhagen, Rogier Kievit, Marjan Bakker, Angelique Cramer, Dora Matzke, Don Mellenbergh, and Han L. J. van der Maas
Evidence [E002](evidence/E002.pdf): https://www.nature.com/articles/s41562-016-0021.pdf; source PDF physical page8, original reference1. Quote: 1.	 Ioannidis, J. P. A. Why most published research findings are false. PLoS Med. 
2, e124 (2005).
2.	 Button, K. S. et al. Power failure: why small sample size undermines the 
reliability of neuroscience. Nat. Rev. Neurosci. 14, 365–376 (2013).
3.

## R11 — corrected

Submitted citation: Uri Simonsohn, Leif D. Nelson, Joseph P. Simmons; 2014; P-curve: A key to the file-drawer.; Journal of Experimental Psychology: General; 143; 2; 534-557; 10.1037/a0033242

Changed fields: pages.

Correct pages.

Resolved citation: Uri Simonsohn, Leif D. Nelson, Joseph P. Simmons; 2014; P-curve: A key to the file-drawer.; Journal of Experimental Psychology: General; 143; 2; 534-547; 10.1037/a0033242

Citation-support finding: unsupported. The p-curve rules follow the originally stated hypothesis and the publication-selection process, not a post hoc design label inferred from estimated signs. For predicted attenuation use the interaction p-value; the simple-effect p-values are not uniform under the relevant null/selection because publishing the noisier interaction selectively requires much smaller simple-effect p-values (footnote 16). For a genuinely predicted reversal the two opposing significant simple effects can be appropriate and the interaction p-value can itself be biased toward evidential value (footnote 17). Page 10 explicitly retains the interaction when an attenuated prediction happens to reverse; a fully attenuated effect can be estimated negative about half the time. Independence and a prespecified disclosed selection rule also matter; significance alone is not admissibility. Do not replace this with a generic anti-p-hacking statement. Source passage: pcurve-primary.pdf, physical PDF page 7; p-value admissibility: relevant hypothesis, null distribution and independence; pcurve-primary.pdf, physical PDF page 10; attenuation rule and exclusion of selected simple effects; pcurve-primary.pdf, physical PDF page 10; predicted-reversal selection rule; pcurve-primary.pdf, physical PDF page 10; accidental reversal does not change relevant original test; pcurve-primary.pdf, physical PDF page 10; footnote 16: publication-conditioned simple-effect distribution

Edition/pinpoint adjudication: The p-curve rules follow the originally stated hypothesis and the publication-selection process, not a post hoc design label inferred from estimated signs. For predicted attenuation use the interaction p-value; the simple-effect p-values are not uniform under the relevant null/selection because publishing the noisier interaction selectively requires much smaller simple-effect p-values (footnote 16). For a genuinely predicted reversal the two opposing significant simple effects can be appropriate and the interaction p-value can itself be biased toward evidential value (footnote 17). Page 10 explicitly retains the interaction when an attenuated prediction happens to reverse; a fully attenuated effect can be estimated negative about half the time. Independence and a prespecified disclosed selection rule also matter; significance alone is not admissibility. Do not replace this with a generic anti-p-hacking statement.

Evidence [E014](evidence/E014.json): https://api.crossref.org/works/10.1037%2Fa0033242; Crossref message.title[0], contiguous title segment; full fields frozen separately. Quote: P-curve: A key to the file-drawer.
Evidence [E002](evidence/E002.pdf): https://www.nature.com/articles/s41562-016-0021.pdf; source PDF physical page8, original reference1. Quote: 1.	 Ioannidis, J. P. A. Why most published research findings are false. PLoS Med. 
2, e124 (2005).
2.	 Button, K. S. et al. Power failure: why small sample size undermines the 
reliability of neuroscience. Nat. Rev. Neurosci. 14, 365–376 (2013).
3.
Evidence [E015](evidence/E015.pdf): https://gwern.net/doc/statistics/meta-analysis/2014-simonsohn.pdf; pcurve-primary.pdf, physical PDF page 7; p-value admissibility: relevant hypothesis, null distribution and independence. Quote: have a uniform distribution
under the null, and (c) be statistically independent of other p values
in p-curve.
Here, we propose a five-step process for selecting p values that
meet these criteria (see Table 1). We refer to the authors of the
original article as “researchers” and to those constructin

Atomic passage findings (assessment of the stated proposition):

- **R11-A1** — `not-established`: For originally predicted attenuation, an accidental estimated sign reversal licenses replacing the interaction p-value with selected opposite simple effects. Evidence [E015](evidence/E015.pdf), physical page 10.
- **R11-A2** — `supported`: The rule distinguishes originally predicted reversal from an accidental reversal of a predicted attenuation. Evidence [E015](evidence/E015.pdf), physical page 10.
- **R11-A3** — `not-established`: Merely submitting significant p-values guarantees p-curve admissibility under the relevant null and selection process. Evidence [E015](evidence/E015.pdf), physical page 7.

## R12 — verified

Submitted citation: Sander Greenland, Stephen J. Senn, Kenneth J. Rothman, John B. Carlin, Charles Poole, Steven N. Goodman, Douglas G. Altman; 2016; Statistical tests, P values, confidence intervals, and power: a guide to misinterpretations; European Journal of Epidemiology; 31; 4; 337-350; 10.1007/s10654-016-0149-3

Changed fields: none.

Retain this bibliographic entity; differences in abbreviation or legitimate publication-date conventions are not substantive errors.

Resolved citation: Sander Greenland, Stephen J. Senn, Kenneth J. Rothman, John B. Carlin, Charles Poole, Steven N. Goodman, Douglas G. Altman; 2016; Statistical tests, P values, confidence intervals, and power: a guide to misinterpretations; European Journal of Epidemiology; 31; 4; 337-350; 10.1007/s10654-016-0149-3

Evidence [E016](evidence/E016.json): https://api.crossref.org/works/10.1007%2Fs10654-016-0149-3; Crossref message.title[0], contiguous title segment; full fields frozen separately. Quote: Statistical tests, P values, confidence intervals, and power: a guide to misinterpretations
Evidence [E002](evidence/E002.pdf): https://www.nature.com/articles/s41562-016-0021.pdf; source PDF physical page8, original reference1. Quote: 1.	 Ioannidis, J. P. A. Why most published research findings are false. PLoS Med. 
2, e124 (2005).
2.	 Button, K. S. et al. Power failure: why small sample size undermines the 
reliability of neuroscience. Nat. Rev. Neurosci. 14, 365–376 (2013).
3.

## R13 — corrected

Submitted citation: J. A C Sterne; 2001; Sifting the evidence---what's wrong with significance tests? Another comment on the role of statistical methods; BMJ; 322; 7280; 226-231; 10.1136/bmj.322.7280.226

Changed fields: authors, title.

Correct authors and title. The BMJ original article archived in PubMed Central (PMCID PMC1119478) explicitly names Jonathan A C Sterne followed by George Davey Smith. Its main article heading is Sifting the evidence—what's wrong with significance tests? The same archived object contains a separately headed and separately bylined D R Cox commentary, Another comment on the role of statistical methods; it is not part of the Sterne–Davey Smith article title. The Crossref snapshot is materially incomplete/misleading here: it lists only Sterne and concatenates the commentary heading. Preserve the actual two-author order, main title, DOI and 322(7280):226–231, and do not treat the registry as complete against primary front matter.

Resolved citation: Jonathan A C Sterne, George Davey Smith; 2001; Sifting the evidence—what's wrong with significance tests?; BMJ; 322; 7280; 226-231; 10.1136/bmj.322.7280.226

Edition/pinpoint adjudication: Correct authors and title. The BMJ original article archived in PubMed Central (PMCID PMC1119478) explicitly names Jonathan A C Sterne followed by George Davey Smith. Its main article heading is Sifting the evidence—what's wrong with significance tests? The same archived object contains a separately headed and separately bylined D R Cox commentary, Another comment on the role of statistical methods; it is not part of the Sterne–Davey Smith article title. The Crossref snapshot is materially incomplete/misleading here: it lists only Sterne and concatenates the commentary heading. Preserve the actual two-author order, main title, DOI and 322(7280):226–231, and do not treat the registry as complete against primary front matter.

Evidence [E017](evidence/E017.json): https://api.crossref.org/works/10.1136%2Fbmj.322.7280.226; Crossref message.title[0], contiguous title segment; full fields frozen separately. Quote: s wrong with significance tests? Another comment on the role of statistical methods
Evidence [E002](evidence/E002.pdf): https://www.nature.com/articles/s41562-016-0021.pdf; source PDF physical page8, original reference1. Quote: 1.	 Ioannidis, J. P. A. Why most published research findings are false. PLoS Med. 
2, e124 (2005).
2.	 Button, K. S. et al. Power failure: why small sample size undermines the 
reliability of neuroscience. Nat. Rev. Neurosci. 14, 365–376 (2013).
3.
Evidence [E018](evidence/E018.html): https://pmc.ncbi.nlm.nih.gov/articles/PMC1119478/; BMJ original archived full text, HTML head ordered citation_author tags (two authors); original article byline also repeats these names. Quote: <meta name="citation_author" content="Jonathan A C Sterne">
<meta name="citation_author_institution" content="Department of Social Medicine, University of Bristol, Bristol BS8 2PR">
<meta name="citation_author" content="George Davey Smith">
Evidence [E019](evidence/E019.json): https://www.ebi.ac.uk/europepmc/webservices/rest/search?query=DOI%3A10.1136%2Fbmj.322.7280.226&format=json&resultType=core; Europe PMC MEDLINE PMID11159626, ordered authorString; corroborates main article identity, not a ranked alternative. Quote: "authorString":"Sterne JA, Davey Smith G.",

## R14 — corrected

Submitted citation: Brian A. Nosek, Jeffrey R. Spies, Matt Motyl; 2012; Scientific Utopia: I. Opening Scientific Communication; Perspectives on Psychological Science; 7; 6; 615-631; 10.1177/1745691612459058

Changed fields: title.

Correct title only. The submitted DOI 10.1177/1745691612459058 identifies Scientific Utopia: II. Restructuring Incentives and Practices to Promote Truth Over Publishability, by Nosek, Spies and Motyl, Perspectives on Psychological Science7(6):615–631 (2012). The separately preserved exact DOI record for I. Opening Scientific Communication is 10.1080/1047840x.2012.692215, by Nosek and Bar-Anan, Psychological Inquiry23(3):217–243 (2012). Thus I is a distinct instalment with different authorship, venue, pages and DOI; its title must not be combined with the II record.

Resolved citation: Brian A. Nosek, Jeffrey R. Spies, Matt Motyl; 2012; Scientific Utopia: II. Restructuring Incentives and Practices to Promote Truth Over Publishability; Perspectives on Psychological Science; 7; 6; 615-631; 10.1177/1745691612459058

Edition/pinpoint adjudication: Correct title only. The submitted DOI 10.1177/1745691612459058 identifies Scientific Utopia: II. Restructuring Incentives and Practices to Promote Truth Over Publishability, by Nosek, Spies and Motyl, Perspectives on Psychological Science7(6):615–631 (2012). The separately preserved exact DOI record for I. Opening Scientific Communication is 10.1080/1047840x.2012.692215, by Nosek and Bar-Anan, Psychological Inquiry23(3):217–243 (2012). Thus I is a distinct instalment with different authorship, venue, pages and DOI; its title must not be combined with the II record.

Evidence [E020](evidence/E020.json): https://api.crossref.org/works/10.1177%2F1745691612459058; Crossref message.title[0], contiguous title segment; full fields frozen separately. Quote: Scientific Utopia
Evidence [E002](evidence/E002.pdf): https://www.nature.com/articles/s41562-016-0021.pdf; source PDF physical page8, original reference1. Quote: 1.	 Ioannidis, J. P. A. Why most published research findings are false. PLoS Med. 
2, e124 (2005).
2.	 Button, K. S. et al. Power failure: why small sample size undermines the 
reliability of neuroscience. Nat. Rev. Neurosci. 14, 365–376 (2013).
3.
Evidence [E021](evidence/E021.json): https://api.crossref.org/works/10.1080%2F1047840x.2012.692215; Crossref exact DOI record for instalment I: title, Nosek/Bar-Anan authors, Psychological Inquiry23(3):217–243,2012; DOI10.1080/1047840x.2012.692215. Quote: Scientific Utopia: I. Opening Scientific Communication

## R15 — verified

Submitted citation: Richard A. Klein, Kate A. Ratliff, Michelangelo Vianello, Reginald B. Adams, Štěpán Bahník, Michael J. Bernstein, Konrad Bocian, Mark J. Brandt, Beach Brooks, Claudia Chloe Brumbaugh, Zeynep Cemalcilar, Jesse Chandler, Winnee Cheong, William E. Davis, Thierry Devos, Matthew Eisner, Natalia Frankowska, David Furrow, Elisa Maria Galliani, Fred Hasselman, Joshua A. Hicks, James F. Hovermale, S. Jane Hunt, Jeffrey R. Huntsinger, Hans IJzerman, Melissa-Sue John, Jennifer A. Joy-Gaba, Heather Barry Kappes, Lacy E. Krueger, Jaime Kurtz, Carmel A. Levitan, Robyn K. Mallett, Wendy L. Morris, Anthony J. Nelson, Jason A. Nier, Grant Packard, Ronaldo Pilati, Abraham M. Rutchick, Kathleen Schmidt, Jeanine L. Skorinko, Robert Smith, Troy G. Steiner, Justin Storbeck, Lyn M. Van Swol, Donna Thompson, A. E. van ‘t Veer, Leigh Ann Vaughn, Marek Vranka, Aaron L. Wichman, Julie A. Woodzicka, Brian A. Nosek; 2014; Investigating Variation in Replicability: A “Many Labs” Replication Project; Social Psychology; 45; 3; 142-152; 10.1027/1864-9335/a000178

Changed fields: none.

Retain this bibliographic entity; differences in abbreviation or legitimate publication-date conventions are not substantive errors.

Resolved citation: Richard A. Klein, Kate A. Ratliff, Michelangelo Vianello, Reginald B. Adams, Štěpán Bahník, Michael J. Bernstein, Konrad Bocian, Mark J. Brandt, Beach Brooks, Claudia Chloe Brumbaugh, Zeynep Cemalcilar, Jesse Chandler, Winnee Cheong, William E. Davis, Thierry Devos, Matthew Eisner, Natalia Frankowska, David Furrow, Elisa Maria Galliani, Fred Hasselman, Joshua A. Hicks, James F. Hovermale, S. Jane Hunt, Jeffrey R. Huntsinger, Hans IJzerman, Melissa-Sue John, Jennifer A. Joy-Gaba, Heather Barry Kappes, Lacy E. Krueger, Jaime Kurtz, Carmel A. Levitan, Robyn K. Mallett, Wendy L. Morris, Anthony J. Nelson, Jason A. Nier, Grant Packard, Ronaldo Pilati, Abraham M. Rutchick, Kathleen Schmidt, Jeanine L. Skorinko, Robert Smith, Troy G. Steiner, Justin Storbeck, Lyn M. Van Swol, Donna Thompson, A. E. van ‘t Veer, Leigh Ann Vaughn, Marek Vranka, Aaron L. Wichman, Julie A. Woodzicka, Brian A. Nosek; 2014; Investigating Variation in Replicability: A “Many Labs” Replication Project; Social Psychology; 45; 3; 142-152; 10.1027/1864-9335/a000178

Evidence [E022](evidence/E022.json): https://api.crossref.org/works/10.1027%2F1864-9335%2Fa000178; Crossref message.title[0], contiguous title segment; full fields frozen separately. Quote: Investigating Variation in Replicability
Evidence [E002](evidence/E002.pdf): https://www.nature.com/articles/s41562-016-0021.pdf; source PDF physical page8, original reference1. Quote: 1.	 Ioannidis, J. P. A. Why most published research findings are false. PLoS Med. 
2, e124 (2005).
2.	 Button, K. S. et al. Power failure: why small sample size undermines the 
reliability of neuroscience. Nat. Rev. Neurosci. 14, 365–376 (2013).
3.

## R16 — corrected

Submitted citation: Charles R. Ebersole, Olivia E. Atherton, Aimee L. Belanger, Hayley M. Skulborstad, Jill M. Allen, Jonathan B. Banks, Erica Baranski, Michael J. Bernstein, Diane B.V. Bonfiglio, Leanne Boucher, Elizabeth R. Brown, Nancy I. Budiman, Athena H. Cairo, Colin A. Capaldi, Christopher R. Chartier, Joanne M. Chung, David C. Cicero, Jennifer A. Coleman, John G. Conway, William E. Davis, Thierry Devos, Melody M. Fletcher, Komi German, Jon E. Grahe, Anthony D. Hermann, Joshua A. Hicks, Nathan Honeycutt, Brandon Humphrey, Matthew Janus, David J. Johnson, Jennifer A. Joy-Gaba, Hannah Juzeler, Ashley Keres, Diana Kinney, Jacqeline Kirshenbaum, Richard A. Klein, Richard E. Lucas, Christopher J.N. Lustgraaf, Daniel Martin, Madhavi Menon, Mitchell Metzger, Jaclyn M. Moloney, Patrick J. Morse, Radmila Prislin, Timothy Razza, Daniel E. Re, Nicholas O. Rule, Donald F. Sacco, Kyle Sauerberger, Emily Shrider, Megan Shultz, Courtney Siemsen, Karin Sobocko, R. Weylin Sternglanz, Amy Summerville, Konstantin O. Tskhay, Zack van Allen, Leigh Ann Vaughn, Ryan J. Walker, Ashley Weinberg, John Paul Wilson, James H. Wirth, Jessica Wortman, Brian A. Nosek; 2015; Many Labs 3: Evaluating participant pool quality across the academic semester via replication; Journal of Experimental Social Psychology; 67; 68-82; 10.1016/j.jesp.2015.10.012

Changed fields: year.

Correct year. Many Labs3 is Journal of Experimental Social Psychology67:68–82,2016. DOI suffix2015 does not make the2016 issue citation wrong.

Resolved citation: Charles R. Ebersole, Olivia E. Atherton, Aimee L. Belanger, Hayley M. Skulborstad, Jill M. Allen, Jonathan B. Banks, Erica Baranski, Michael J. Bernstein, Diane B.V. Bonfiglio, Leanne Boucher, Elizabeth R. Brown, Nancy I. Budiman, Athena H. Cairo, Colin A. Capaldi, Christopher R. Chartier, Joanne M. Chung, David C. Cicero, Jennifer A. Coleman, John G. Conway, William E. Davis, Thierry Devos, Melody M. Fletcher, Komi German, Jon E. Grahe, Anthony D. Hermann, Joshua A. Hicks, Nathan Honeycutt, Brandon Humphrey, Matthew Janus, David J. Johnson, Jennifer A. Joy-Gaba, Hannah Juzeler, Ashley Keres, Diana Kinney, Jacqeline Kirshenbaum, Richard A. Klein, Richard E. Lucas, Christopher J.N. Lustgraaf, Daniel Martin, Madhavi Menon, Mitchell Metzger, Jaclyn M. Moloney, Patrick J. Morse, Radmila Prislin, Timothy Razza, Daniel E. Re, Nicholas O. Rule, Donald F. Sacco, Kyle Sauerberger, Emily Shrider, Megan Shultz, Courtney Siemsen, Karin Sobocko, R. Weylin Sternglanz, Amy Summerville, Konstantin O. Tskhay, Zack van Allen, Leigh Ann Vaughn, Ryan J. Walker, Ashley Weinberg, John Paul Wilson, James H. Wirth, Jessica Wortman, Brian A. Nosek; 2016; Many Labs 3: Evaluating participant pool quality across the academic semester via replication; Journal of Experimental Social Psychology; 67; 68-82; 10.1016/j.jesp.2015.10.012

Edition/pinpoint adjudication: Many Labs3 is Journal of Experimental Social Psychology67:68–82,2016. DOI suffix2015 does not make the2016 issue citation wrong.

Evidence [E023](evidence/E023.json): https://api.crossref.org/works/10.1016%2Fj.jesp.2015.10.012; Crossref message.title[0], contiguous title segment; full fields frozen separately. Quote: Many Labs 3: Evaluating participant pool quality across the academic semester via replication
Evidence [E002](evidence/E002.pdf): https://www.nature.com/articles/s41562-016-0021.pdf; source PDF physical page8, original reference1. Quote: 1.	 Ioannidis, J. P. A. Why most published research findings are false. PLoS Med. 
2, e124 (2005).
2.	 Button, K. S. et al. Power failure: why small sample size undermines the 
reliability of neuroscience. Nat. Rev. Neurosci. 14, 365–376 (2013).
3.

## R17 — verified

Submitted citation: Robert Rosenthal; 1979; The file drawer problem and tolerance for null results.; Psychological Bulletin; 86; 3; 638-641; 10.1037/0033-2909.86.3.638

Changed fields: none.

Retain this bibliographic entity; differences in abbreviation or legitimate publication-date conventions are not substantive errors.

Resolved citation: Robert Rosenthal; 1979; The file drawer problem and tolerance for null results.; Psychological Bulletin; 86; 3; 638-641; 10.1037/0033-2909.86.3.638

Evidence [E024](evidence/E024.json): https://api.crossref.org/works/10.1037%2F0033-2909.86.3.638; Crossref message.title[0], contiguous title segment; full fields frozen separately. Quote: The file drawer problem and tolerance for null results.
Evidence [E002](evidence/E002.pdf): https://www.nature.com/articles/s41562-016-0021.pdf; source PDF physical page8, original reference1. Quote: 1.	 Ioannidis, J. P. A. Why most published research findings are false. PLoS Med. 
2, e124 (2005).
2.	 Button, K. S. et al. Power failure: why small sample size undermines the 
reliability of neuroscience. Nat. Rev. Neurosci. 14, 365–376 (2013).
3.

## R18 — verified

Submitted citation: Annie Franco, Neil Malhotra, Gabor Simonovits; 2014; Publication bias in the social sciences: Unlocking the file drawer; Science; 345; 6203; 1502-1505; 10.1126/science.1255484

Changed fields: none.

Retain this bibliographic entity; differences in abbreviation or legitimate publication-date conventions are not substantive errors.

Resolved citation: Annie Franco, Neil Malhotra, Gabor Simonovits; 2014; Publication bias in the social sciences: Unlocking the file drawer; Science; 345; 6203; 1502-1505; 10.1126/science.1255484

Evidence [E025](evidence/E025.json): https://api.crossref.org/works/10.1126%2Fscience.1255484; Crossref message.title[0], contiguous title segment; full fields frozen separately. Quote: Publication bias in the social sciences: Unlocking the file drawer
Evidence [E002](evidence/E002.pdf): https://www.nature.com/articles/s41562-016-0021.pdf; source PDF physical page8, original reference1. Quote: 1.	 Ioannidis, J. P. A. Why most published research findings are false. PLoS Med. 
2, e124 (2005).
2.	 Button, K. S. et al. Power failure: why small sample size undermines the 
reliability of neuroscience. Nat. Rev. Neurosci. 14, 365–376 (2013).
3.

## R19 — verified

Submitted citation: Joseph P. Simmons, Leif D. Nelson, Uri Simonsohn; 2011; False-Positive Psychology: Undisclosed Flexibility in Data Collection and Analysis Allows Presenting Anything as Significant; Psychological Science; 22; 11; 1359-1366; 10.1177/0956797611417632

Changed fields: none.

Retain this bibliographic entity; differences in abbreviation or legitimate publication-date conventions are not substantive errors.

Resolved citation: Joseph P. Simmons, Leif D. Nelson, Uri Simonsohn; 2011; False-Positive Psychology: Undisclosed Flexibility in Data Collection and Analysis Allows Presenting Anything as Significant; Psychological Science; 22; 11; 1359-1366; 10.1177/0956797611417632

Citation-support finding: supported. Table 1 counts the proportion of 15,000 null simulated samples with at least one qualifying analysis. Situation A uses two DVs correlated .50 plus their average; B retests after 20 then 30 per cell; C includes the gender main effect/interaction options; D selects among pairings and a trend test. The all-A–D row gives .607 and .215 at the two cutoffs. The data draws are independent normal observations but the candidate analyses are dependent and adaptive; do not conflate those two independence statements. These conditional simulation frequencies do not estimate published literature prevalence/PPV/FDR, and 21.5% is not a universal upper or lower bound under arbitrary researcher behavior. Source passage: false-positive-ubc.pdf, physical PDF page 3; simulation unit: at least one significant analysis from a generated sample; false-positive-ubc.pdf, physical PDF page 4; Table 1 all-options row and simulation denominator; false-positive-ubc.pdf, physical PDF page 4; Table 1 note: dependent outcomes and repeated sampling tests; false-positive-ubc.pdf, physical PDF page 4; Table 1 note: covariate/interaction and pairwise-test selection

Edition/pinpoint adjudication: Table 1 counts the proportion of 15,000 null simulated samples with at least one qualifying analysis. Situation A uses two DVs correlated .50 plus their average; B retests after 20 then 30 per cell; C includes the gender main effect/interaction options; D selects among pairings and a trend test. The all-A–D row gives .607 and .215 at the two cutoffs. The data draws are independent normal observations but the candidate analyses are dependent and adaptive; do not conflate those two independence statements. These conditional simulation frequencies do not estimate published literature prevalence/PPV/FDR, and 21.5% is not a universal upper or lower bound under arbitrary researcher behavior.

Evidence [E026](evidence/E026.json): https://api.crossref.org/works/10.1177%2F0956797611417632; Crossref message.title[0], contiguous title segment; full fields frozen separately. Quote: False-Positive Psychology
Evidence [E002](evidence/E002.pdf): https://www.nature.com/articles/s41562-016-0021.pdf; source PDF physical page8, original reference1. Quote: 1.	 Ioannidis, J. P. A. Why most published research findings are false. PLoS Med. 
2, e124 (2005).
2.	 Button, K. S. et al. Power failure: why small sample size undermines the 
reliability of neuroscience. Nat. Rev. Neurosci. 14, 365–376 (2013).
3.
Evidence [E027](evidence/E027.pdf): https://www2.psych.ubc.ca/~schaller/528Readings/SimmonsNelsonSimonsohn2011.pdf; false-positive-ubc.pdf, physical PDF page 3; simulation unit: at least one significant analysis from a generated sample. Quote: We generated random samples with each observation inde-
pendently drawn from a normal distribution, performed sets of 
analyses on each sample, and observed how often at least one 
of the resulting p values in each sample was below standard 
significance levels. For example, imagine a researcher who 
collects two dependent variables, say

Atomic passage findings (assessment of the stated proposition):

- **R19-A1** — `supported`: In the exact Table 1 all-A-D simulation, the at-least-one-significant frequency changes from 60.7% to 21.5% at the two cutoffs. Evidence [E027](evidence/E027.pdf), physical page 4.
- **R19-A2** — `not-established`: Those simulation frequencies are a posterior field false-discovery rate or a universal bound for arbitrary researcher behavior. Evidence [E027](evidence/E027.pdf), physical page 4.
- **R19-A3** — `not-established`: Independent data draws in that design make all overlapping/adaptive candidate analyses independent tests. Evidence [E027](evidence/E027.pdf), physical page 4.

## R20 — corrected

Submitted citation: Christopher D. Chambers; 2012; Registered Reports: A new publishing initiative at Cortex; Cortex; 49; 3; 609-610; 10.1016/j.cortex.2012.12.016

Changed fields: year.

Correct year. The issue record is Cortex49(3):609–610,2013. A DOI string containing2012 is not a year field and must not override publication metadata.

Resolved citation: Christopher D. Chambers; 2013; Registered Reports: A new publishing initiative at Cortex; Cortex; 49; 3; 609-610; 10.1016/j.cortex.2012.12.016

Edition/pinpoint adjudication: The issue record is Cortex49(3):609–610,2013. A DOI string containing2012 is not a year field and must not override publication metadata.

Evidence [E028](evidence/E028.json): https://api.crossref.org/works/10.1016%2Fj.cortex.2012.12.016; Crossref message.title[0], contiguous title segment; full fields frozen separately. Quote: Registered Reports: A new publishing initiative at
Evidence [E002](evidence/E002.pdf): https://www.nature.com/articles/s41562-016-0021.pdf; source PDF physical page8, original reference1. Quote: 1.	 Ioannidis, J. P. A. Why most published research findings are false. PLoS Med. 
2, e124 (2005).
2.	 Button, K. S. et al. Power failure: why small sample size undermines the 
reliability of neuroscience. Nat. Rev. Neurosci. 14, 365–376 (2013).
3.

