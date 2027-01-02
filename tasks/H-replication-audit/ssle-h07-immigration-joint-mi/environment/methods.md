# Result-free human-source methods

Marta Kołczyńska, Replication of a Research Claim from McLaren (2012). Human preregistration excerpts: lines 248–253 and 825–847.

        direction of hypotheses been stated? (Example: “Customers’ mean choice satisfaction
        will be​ ​higher in the CvSS architecture condition than in the standard attribute-by-
        attribute architecture condition.”)
   ● Does the list of hypotheses/tests indicate whether additional hypotheses are taken from
        the original study or modified/added by the team?

Beyond the replication of the focal analysis from the original study, it is at your discretion to test
the claim using other analytic approaches as a check of the robustness of the claim. The
original test should be listed first and be clearly distinguished from any other tests. If you are
testing additional confirmatory hypotheses, describe them in the same order as you numbered
them in the “Hypotheses” section above and make clear reference to the specific hypothesis
being tested for each.

Specific points to keep in mind (please also consult the ​Reviewer Criteria​):
   ● Does the preregistration specify which statistical model will be used to provide the ‘focal
        evidence’ for the SCORE test (e.g. a regression coefficient in a larger multiple regression
        model), and does it correspond closely to the model and evidence from the original
        study?
   ● Does the preregistration describe each variable that will be included in the focal analysis,
        and what role each variable has (e.g. dependent variable, independent variable)?
   ● Does the preregistration include a detailed specification of the focal analysis, including
        interactions, lagged terms, controls, etc.?



For the purposes of SCORE, to test ​H*​ in line with the original paper, [I/we] will use...

[CONTINUE QUESTION 19 RESPONSE HERE]


Human data_analysis_code.R, June 26 2020: lines 33–57, 116–124, 181–190, 218–226. Numerical output omitted.

## 1.1. Packages ----------

library(lme4) # for estimating multi-level models
library(mice) # for imputation and analyzing imputed data


# 2. Reading in the data ----------

# complete-case survey data
data_clean_5pct <- readRDS("data_clean_5pct.rds")

# imputed data
data_imp_5pct <- readRDS("data_imp_5pct.rds")


# 3. Analyses -----------

## 3.1 Main analysis (complete cases, weights) -----------

m1 <- lmer(trstprl_rev ~ imm_concern + happy_rev + stflife_rev + sclmeet_rev + distrust_soc +
             stfeco_rev + hincfel + stfhlth_rev + stfedu_rev +
             vote_gov + vote_frparty + lrscale + hhinc_std + agea + educ + female + 
             vote_share_fr + socexp + lt_imm_cntry + wgi + gdppc + unemp + (1 | cntry),
           weights = pspwght,
           data = data_clean_5pct)
## 3.2 Auxiliary analysis 1 (complete cases, no weights) -----------

m2 <- lmer(trstprl_rev ~ imm_concern + happy_rev + stflife_rev + sclmeet_rev + distrust_soc +
             stfeco_rev + hincfel + stfhlth_rev + stfedu_rev +
             vote_gov + vote_frparty + lrscale + hhinc_std + agea + educ + female + 
             vote_share_fr + socexp + lt_imm_cntry + wgi + gdppc + unemp + (1 | cntry),
           data = data_clean_5pct)

summary(m2)
## 3.3 Auxiliary analysis 2 (imputed data, weights) -----------

fitimp1 <- with(data_imp_5pct,
               lmer(trstprl_rev ~ imm_concern + happy_rev + stflife_rev + sclmeet_rev + distrust_soc +
                      stfeco_rev + hincfel + stfhlth_rev + stfedu_rev +
                      vote_gov + vote_frparty + lrscale + hhinc_std + agea + educ + female + 
                      vote_share_fr + socexp + lt_imm_cntry + wgi + gdppc + unemp + (1 | cntry),
                    weights = pspwght))

summary(pool(fitimp1))
## 3.4 Auxiliary analysis 3 (imputed data, no weights) -----------

fitimp2 <- with(data_imp_5pct,
                lmer(trstprl_rev ~ imm_concern + happy_rev + stflife_rev + sclmeet_rev + distrust_soc +
                       stfeco_rev + hincfel + stfhlth_rev + stfedu_rev +
                       vote_gov + vote_frparty + lrscale + hhinc_std + agea + educ + female + 
                       vote_share_fr + socexp + lt_imm_cntry + wgi + gdppc + unemp + (1 | cntry)))

summary(pool(fitimp2))
