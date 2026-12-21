# Visual reference, read during production

Harvard JCHS, America's Rental Housing 2026, Figure 24, printed page 29 (PDF page 31), and Figure 25, printed page 30 (PDF page 32).
Source: https://www.jchs.harvard.edu/sites/default/files/reports/files/Harvard_JCHS_Americas_Rental_Housing_2026.pdf

Figure 24 places income groups on a shared axis and compares rent-and-utilities income shares across years, with an external legend and source notes. Its note excludes non-cash renters and specifies household-level shares. Figure 25 compares changes in income remaining after housing payments across income groups; its notes specify inflation adjustment and omit 2020. These are complementary ratio and remaining-income visual perspectives, not the present study's thresholds or estimated quantities. We transfer clear shared axes, direct units, group comparisons and separate notes. No national values are transferred into the DC outputs. The retained page PNG is a visual reference; the complete report is production-only and is not redistributed in the task materials.

The report's Figure 23 note assigns severe burden to zero/negative-income households and treats no-cash renters as unburdened. Our public contract instead excludes no-cash renters, excludes nonpositive incomes from ratio denominators, and includes them in residual denominators. Thus a direct numeric replication claim would be incorrect.

The linked working-paper research page was also retrieved:
https://www.jchs.harvard.edu/research-areas/working-papers/rent-eats-more-residual-income-housing-cost-burdens-2019-2023
No method attributed to that paper is required or claimed here.

# Census source interpretation

2024 PUMS dictionary: ADJINC and ADJHSG have six implied decimal places. GRNTP is monthly gross rent, adjusted with ADJHSG; HINCP is income over the past 12 months, adjusted with ADJINC. TYPEHUGQ distinguishes housing units and institutional/noninstitutional group quarters; TEN distinguishes paying rent and occupying without payment. The original dictionary is supplied.

2024 Accuracy of the PUMS, printed pages 12-13, explains that each replicate estimate is computed by the same procedure as the full-sample estimate, and uses squared replicate deviations from the full estimate. The displayed formula is SE(X)=sqrt((4/80)*sum_r(X_r-X)^2). It also warns that zero SDR standard errors for uncontrolled estimates require alternative treatment and that replicate weights can be negative in some populations. The original government PDF is supplied. Our cash-renter housing sample has nonnegative weights. We report pointwise normal 95% intervals, not the document's illustrated 90% intervals, and flag discrete zero-SE outcomes as descriptive only.
