# Sources and verified visual anchor

Census Bureau 2024 ACS one-year DC complete person microdata:
https://www2.census.gov/programs-surveys/acs/data/pums/2024/1-Year/csv_pdc.zip
ZIP original SHA256 8e7e51aae5f3ddb7b63aae56eaadcfcdfb3fe2b15bcbdc0f1b8c78a6a76b8631.
Unmodified member psam_p11.csv SHA256
50d60ef14b248da2bc1cc9a9df3be4aa51a0b385fcec7c6a962e76d26f1c0788.
Contains all 6547 original person records and all fields; not a precleaned extract.

Official dictionary:
https://www2.census.gov/programs-surveys/acs/tech_docs/pums/data_dict/PUMS_Data_Dictionary_2024.txt
Read actual variable definitions: WAGP is wage/salary income in the past twelve
months, not hourly wages; multiply ADJINC with six implied decimals. WKWN is
weeks worked1..52, WKHP usual hours1..98 or99 meaning99 or more. SCHL20 is
associate degree,21 bachelor,22 master,23 professional,24 doctorate. SEX1 male,
2 female describes a source classification, not all gender identities.

Accuracy of the PUMS,2024:
https://www2.census.gov/programs-surveys/acs/tech_docs/pums/accuracy/2024AccuracyPUMS.pdf
Actually read PDF pages11–13: SDR uses all80 replicate estimates, squared
deviations centered at the full-sample estimate, variance factor4/80. Replicate
weights can be zero or negative; they must not silently be clipped for a CDF.
Nonsampling errors and imputation uncertainty are not all included in the SE.
The normal bands here are an additional approximate study choice; the official
document does not establish a finite-sample uniform quantile coverage theorem.
Census public government material is retained unchanged for research.

Paper: James Albrecht, Anders Bjorklund, Susan Vroman, Is There a Glass Ceiling
in Sweden?, IZA Discussion Paper282. Author manuscript obtained from
https://docs.iza.org/dp282.pdf (actual %PDF file,254321 bytes,48 PDF pages),
SHA256 add2527b55ac2959c45e5e21a1819e24560a14db59312c233f67de45bfeaaf3c.
Journal DOI10.1086/344126. Visually inspected actual PDF page36, printed page32:
Figure1, Gender Log Wage Gap, Sweden98. The actual chart has percentile x-axis,
gender-gap y-axis and a rising line with a sharper upper-tail increase. This
provides only a visual anchor for presenting distributional differences; no
Swedish numeric series is transcribed or used as gold. The production text
inspection also located a decomposition chart at PDF page42, but this task
does not require reproducing that paper's algorithm or its outcomes.

paper-anchor.png is a single rendered Figure1 page for research reference.
Copyright remains with the paper owners. The full PDF is production-only in
project .codex-tmp/wage-figure/dp282.pdf, excluded from agent materials; no
redistribution license is asserted. The DC results are independently computed.
