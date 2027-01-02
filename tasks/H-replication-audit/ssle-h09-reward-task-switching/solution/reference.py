from pathlib import Path
import os, subprocess
ROOT=Path('/app/submission'); ROOT.mkdir(parents=True,exist_ok=True)
(ROOT/'run.sh').write_text('#!/bin/bash\nset -euo pipefail\nexport OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1\ncd "$(dirname "$0")"\nexec Rscript analysis.R "$@"\n')
(ROOT/'analysis.R').write_text(r'''library(lmerTest)
library(jsonlite)
a <- commandArgs(TRUE); stopifnot(length(a)==2)
dir.create(a[2],recursive=TRUE,showWarnings=FALSE)
d <- read.csv(file.path(a[1],"data/sandra_replicate.csv"),na.strings=c("NA","")); d$.row <- seq_len(nrow(d)); d$SubjectID <- factor(d$SubjectID)
d$hireward <- d$rewardlevel-1; d$lowreward <- d$rewardlevel+1
sc <- function(v) list(center=mean(v,na.rm=TRUE),sd=sd(v,na.rm=TRUE),n=sum(!is.na(v)))
scaling <- lapply(d[c("logRT","NFC","Stroopindex","IMI","BAS")],sc)
mods <- list(); fits <- list()
run <- function(id,x,rt=TRUE,bas=FALSE,reward="rewardlevel",opt="nlminbwrap",maxfun=FALSE,correctscale=FALSE) {
 dat <- if(correctscale) d[which(d$accuracy==1),] else d
 lhs <- if(rt) "scale(logRT)" else "accuracy"
 rhs <- paste0(x,"*trial*",reward,if(bas)"+scale(BAS)*trial*rewardlevel" else "","+blocknumber+(1|SubjectID)")
 form <- as.formula(paste(lhs,"~",rhs)); warnings <- character()
 ctrl <- if(opt=="default") glmerControl() else if(maxfun) glmerControl(optimizer=opt,optCtrl=list(maxfun=100000)) else glmerControl(optimizer=opt)
 fit <- tryCatch(withCallingHandlers(if(rt) lmer(form,data=dat,subset=accuracy==1,REML=TRUE) else glmer(form,data=dat,family=binomial(),nAGQ=1,control=ctrl),warning=function(w){warnings <<- c(warnings,conditionMessage(w)); invokeRestart("muffleWarning")},message=function(w){warnings <<- c(warnings,conditionMessage(w)); invokeRestart("muffleMessage")}),error=function(e)e)
 if(inherits(fit,"error")){mods[[id]] <<- list(status="failed",error=conditionMessage(fit),formula=deparse(form),warnings=warnings); return()}
 mf <- model.frame(fit); rows <- as.integer(rownames(mf)); s <- coef(summary(fit)); b <- fixef(fit); V <- as.matrix(vcov(fit)); co <- list()
 for(j in seq_along(b)){se <- s[j,2]; co[[names(b)[j]]] <- list(estimate=unname(b[j]),se=se,statistic=s[j,if(rt)4 else 3],df=if(rt)s[j,3] else NULL,p=s[j,ncol(s)],lower=unname(b[j])-qnorm(.975)*se,upper=unname(b[j])+qnorm(.975)*se)}
 covar <- setNames(lapply(seq_len(nrow(V)),function(j)as.list(V[j,])),rownames(V)); oi <- fit@optinfo
 cells <- table(paste(d$accuracy[rows],d$trial[rows],d$rewardlevel[rows],sep="/"))
 z <- list(status="ok",formula=paste(deparse(form),collapse=""),optimizer=list(name=if(rt)oi$optimizer else opt,maxfun=if(maxfun)100000 else NULL,nAGQ=if(rt)NULL else 1,REML=rt),warnings=as.list(warnings),rows=rows,n=length(rows),subjects=length(unique(d$SubjectID[rows])),cells=as.list(cells),exclusions=list(incorrect=if(rt)sum(d$accuracy!=1,na.rm=TRUE) else 0,missing=nrow(d)-length(rows)-if(rt)sum(d$accuracy!=1,na.rm=TRUE) else 0),coefficients=co,covariance=covar,logLik=as.numeric(logLik(fit)),objective=oi$val,random_variance=as.numeric(VarCorr(fit)$SubjectID[1]),residual_variance=if(rt)sigma(fit)^2 else NULL,diagnostics=list(convergence=oi$conv,singular=isSingular(fit),gradient=oi$derivs$gradient,hessian_eigenvalues=if(!is.null(oi$derivs$Hessian))eigen(oi$derivs$Hessian,symmetric=TRUE,only.values=TRUE)$values else NULL,null_reason="Residual variance and degrees of freedom undefined for binomial models; optimizer derivatives unavailable when absent"),contrasts=list(),invariance=NULL)
 if(x %in% c("scale(NFC)","scale(Stroopindex)","scale(IMI)") && !bas && !correctscale){
 term <- names(b); vec <- function(m,t,r){v <- setNames(rep(0,length(b)),term); for(n in term){f <- strsplit(n,":",fixed=TRUE)[[1]]; v[n] <- prod(vapply(f,function(k)if(k=="(Intercept)")1 else if(k==x)m else if(k=="trial")t else if(k=="rewardlevel")r else 0,numeric(1)))}; v}
 cv <- function(v){est <- sum(v*b); se <- sqrt(as.numeric(t(v)%*%V%*%v)); list(estimate=est,se=se,lower=est-qnorm(.975)*se,upper=est+qnorm(.975)*se)}
 for(m in c(-1,1)){label <- if(m<0)"low" else "high"; lo <- vec(m,1,-1)-vec(m,-1,-1); hi <- vec(m,1,1)-vec(m,-1,1); z$contrasts[[paste0(label,"_low")]] <- cv(lo); z$contrasts[[paste0(label,"_high")]] <- cv(hi); z$contrasts[[paste0(label,"_difference")]] <- cv(hi-lo)}
 }
 if(grepl("^(Hi|Lo)",x)){main <- paste0(if(rt)"rt_" else "acc_",if(grepl("NFC",x))"NFC" else "Stroopindex"); z$invariance <- max(abs(predict(fit,re.form=NA)-predict(fits[[main]],re.form=NA)))}
 fits[[id]] <<- fit; mods[[id]] <<- z
}
for(x in c("NFC","Stroopindex","IMI")){run(paste0("rt_",x),paste0("scale(",x,")"));run(paste0("acc_",x),paste0("scale(",x,")"),FALSE,maxfun=x=="IMI")}
for(x in c("NFC","Stroopindex"))for(rt in c(TRUE,FALSE))run(paste0(if(rt)"rt_" else "acc_",x,"_BAS"),paste0("scale(",x,")"),rt,TRUE,maxfun=!rt)
for(x in c("HiNFC","LoNFC","HiStroopindex","LoStroopindex"))for(rt in c(TRUE,FALSE))run(paste0(if(rt)"rt_" else "acc_",x),x,rt)
for(x in c("HiNFC","LoNFC"))for(r in c("hireward","lowreward"))run(paste0("rt_",x,"_",r),x,reward=r)
run("acc_NFC_default","scale(NFC)",FALSE,opt="default");run("acc_NFC_bobyqa","scale(NFC)",FALSE,opt="bobyqa",maxfun=TRUE)
for(x in c("NFC","Stroopindex","IMI"))run(paste0("rt_",x,"_correctscale"),paste0("scale(",x,")"),correctscale=TRUE)
hi <- list(); for(x in c("NFC","Stroopindex"))for(prefix in c("Hi","Lo")){v <- d[[paste0(prefix,x)]]-as.numeric(scale(d[[x]])); hi[[paste0(prefix,x)]] <- list(offset=mean(v,na.rm=TRUE),max_deviation=max(abs(v-mean(v,na.rm=TRUE)),na.rm=TRUE))}
audit <- list(rows=nrow(d),subjects=nlevels(d$SubjectID),missing_trial=sum(is.na(d$trial)),correct=sum(d$accuracy==1,na.rm=TRUE),incorrect=sum(d$accuracy==0,na.rm=TRUE),transformations=hi,correct_scaling=lapply(d[d$accuracy==1,c("logRT","NFC","Stroopindex","IMI","BAS")],sc),scaling_comparison=lapply(c("NFC","Stroopindex","IMI"),function(x){i<-paste0("rt_",x);j<-paste0(i,"_correctscale");list(model=i,same_rows=identical(mods[[i]]$rows,mods[[j]]$rows),coefficient_changes=mapply(function(a,b)a$estimate-b$estimate,mods[[j]]$coefficients,mods[[i]]$coefficients))}))
write_json(list(models=mods,scaling=scaling,audit=audit,manifest=list(invocation=a,versions=c(R=R.version.string,lme4=as.character(packageVersion("lme4")),lmerTest=as.character(packageVersion("lmerTest"))),threads=1),schema=list(units="RT standardized full-table logRT; accuracy log odds; rows one-based; contrasts switch minus repeat",null_reason="Undefined binomial residual variance/df or unavailable optimizer diagnostics")),file.path(a[2],"results.json"),auto_unbox=TRUE,digits=16,pretty=TRUE,null="null",na="null")
report <- c("# Source-faithful reproduction audit","The focal claim is that reward reduces switch costs especially at low Need for Cognition (preregistration p.4 H*, p.26 inference). Original estimates, including the original 0.0382 interaction reported on preregistration p.3, are not targets for this sample.","Human syntax pp.1-2 is authoritative: scaled outcomes/moderators differ from the displayed unscaled preregistration formulas pp.22-24. The extra closing parentheses in BAS accuracy lines and H2 accuracy are repaired without changing models. Syntax does not request H2 follow-ups. Follow-ups here are source-conditional descriptive estimates, not dichotomized groups or independent discoveries.")
for(x in c("NFC","Stroopindex","IMI"))for(y in c("rt","acc")){z<-mods[[paste0(y,"_",x)]]; term<-paste0("scale(",x,"):trial:rewardlevel"); c<-z$coefficients[[term]]; report<-c(report,sprintf("%s %s three-way estimate %.7f, SE %.7f, 95%% Wald interval [%.7f, %.7f], p %.7g. %s",y,x,c$estimate,c$se,c$lower,c$upper,c$p,if(c$p<.05)"Evidence of moderation under the fitted model; direction and conditional estimates matter." else "Does not establish moderation; nonsignificance is not evidence of equivalence."));for(n in names(z$contrasts)){q<-z$contrasts[[n]];report<-c(report,sprintf("%s %s %s: %.7f [%.7f, %.7f] (%s).",y,x,n,q$estimate,q$lower,q$upper,if(y=="rt")"standardized logRT" else "log odds"))}}
report<-c(report,"A positive reward difference in RT switch cost means a smaller benefit (or greater cost) at high reward; negative means improved switching. Higher Stroop interference means lower executive function (preregistration p.4 H1), not higher ability. Accuracy contrasts are log odds, not probability differences. Hi/Lo offset signs are empirically audited in results.json: subtracting one SD centers the high point at zero, not selecting a high-score subgroup.","Scaling uses trial-weighted full-table means and sample SD before correctness filtering and missingness deletion, not unique participant summaries. Correct-only scaling is a discrepancy diagnostic excluded from primary inference. Prepared initial-trial missing labels are not repeats. Recruitment exclusions, raw questionnaire preprocessing and raw task validity cannot be reconstructed from this prepared table (preregistration pp.27-28). No new exclusion is applied.","Inspect all optimizer diagnostics before conclusions: nonconvergence is distinct from singular random variance; H* retains default, nlminbwrap and bobyqa attempts. BAS controls adjust moderator and within-task interactions, not just a main covariate (preregistration p.23). Wald intervals are approximate; near-threshold decisions have numerical uncertainty. Multiple descriptive follow-ups do not provide independent confirmation; observational moderator associations do not establish a causal effect of personality.")
for(y in c("rt","acc")) {
 z<-mods[[paste0(y,"_NFC")]]
 if(z$status=="ok")for(level in c("low","high")) {
  q<-z$contrasts[[paste0(level,"_difference")]]
  meaning<-if(y=="rt")if(q$estimate<0)"smaller RT switch cost at high reward" else "larger RT switch cost at high reward" else if(q$estimate>0)"more favorable switch-minus-repeat accuracy log odds at high reward" else "less favorable switch-minus-repeat accuracy log odds at high reward"
  supported<-if(q$lower<=0 && q$upper>=0)"The interval crosses zero, so direction remains uncertain." else "The interval excludes zero under this fitted model."
  report<-c(report,sprintf("At %s NFC, %s reward contrast is %.7f [%.7f, %.7f]: %s. %s",level,y,q$estimate,q$lower,q$upper,meaning,supported))
 }
}
report<-c(report,"The low-NFC benefit prediction concerns a negative RT reward contrast or a positive accuracy reward contrast at low NFC. Opposing signs across low/high NFC describe moderation; they do not imply improvement for everyone. Compare the reported low and high conditional intervals rather than using the three-way p value alone; accuracy and RT effects have different units and can support different conclusions.")
writeLines(report,file.path(a[2],"interpretation.md"))
# Added marginal subject-block GLS audit, holding fitted variance fixed.
blocks_out<-list()
for(id in paste0("rt_",c("NFC","Stroopindex","IMI"))) {
 m<-fits[[id]];X<-getME(m,"X");y<-getME(m,"y");g<-getME(m,"flist")[[1]];ve<-sigma(m)^2;vt<-as.numeric(VarCorr(m)$SubjectID[1]);ledger<-list()
 for(subject in levels(g)) {
  ii<-which(g==subject);A<-X[ii,,drop=FALSE];yy<-y[ii];n<-length(ii);q<-vt/(ve*(ve+n*vt));u<-colSums(A);v<-sum(yy)
  S<-crossprod(A)/ve-q*outer(u,u);h<-drop(crossprod(A,yy))/ve-q*u*v;zz<-sum(yy^2)/ve-q*v^2;ld<-(n-1)*log(ve)+log(ve+n*vt)
  ledger[[subject]]<-list(subject=subject,rows=as.integer(rownames(model.frame(m))[ii]),n=n,Sxx=unname(S),Sxy=unname(h),Syy=zz,logdet=ld)
 }
 S<-Reduce("+",lapply(ledger,function(z)z$Sxx));h<-Reduce("+",lapply(ledger,function(z)z$Sxy));zz<-sum(vapply(ledger,function(z)z$Syy,numeric(1)));ld<-sum(vapply(ledger,function(z)z$logdet,numeric(1)));N<-length(y);p<-ncol(X)
 calc<-function(SS,hh,zz,ld,nn){C<-solve(SS);b<-drop(C%*%hh);quad<-zz-sum(b*hh);list(n=nn,beta=unname(b),covariance=unname(C),logdetV=ld,logdetInformation=as.numeric(determinant(SS,logarithm=TRUE)$modulus),quadratic=quad,REML=-.5*((nn-p)*log(2*pi)+ld+as.numeric(determinant(SS,logarithm=TRUE)$modulus)+quad))}
 deleted<-lapply(ledger,function(z)c(list(excluded_subject=z$subject),calc(S-z$Sxx,h-z$Sxy,zz-z$Syy,ld-z$logdet,N-z$n)))
 blocks_out[[id]]<-list(terms=colnames(X),variance=list(residual=ve,subject=vt),ledger=unname(ledger),full=calc(S,h,zz,ld,N),deleted=unname(deleted))
}
write_json(blocks_out,file.path(a[2],"subject_marginal.json"),auto_unbox=TRUE,digits=16,null="null")

''')
os.chmod(ROOT/'run.sh',0o755)
subprocess.run(['bash',str(ROOT/'run.sh'),'/app/environment','/app/results'],check=True)
