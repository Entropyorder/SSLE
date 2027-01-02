#!/usr/bin/env Rscript
# R >= 4.3; clubSandwich >= 0.6 (and its dependencies); base graphics; system zip.
# Install packages into a task-specific library, then set R_LIBS_USER to that path.
# Rscript analysis.R --input /app/workspace --output /app/output
# Optional --audit DIR writes numeric execution records outside the final products.
# This entry reads only the three cohort CSVs and the accompanying report.R source.
options(stringsAsFactors = FALSE, warn = 1)
args <- commandArgs(TRUE)
arg <- function(k, default) {i <- match(k, args); if(is.na(i)) default else args[i+1L]}
input <- normalizePath(arg('--input', '../Workspace'), mustWork=TRUE)
output <- arg('--output', '.'); dir.create(output, recursive=TRUE, showWarnings=FALSE)
output <- normalizePath(output)
audit <- arg('--audit', ''); if(nzchar(audit)) dir.create(audit,recursive=TRUE,showWarnings=FALSE)
script <- sub('^--file=', '', commandArgs()[grepl('^--file=',commandArgs())][1])
script_dir <- dirname(normalizePath(script))
stopifnot(requireNamespace('clubSandwich', quietly=TRUE))
work <- tempfile('awards-'); dir.create(work)
set.seed(20261116)
d <- lapply(c(1999,2000,2001), function(y) read.csv(file.path(input,paste0('cohort_',y,'.csv'))))
names(d) <- c('1999','2000','2001')
for(k in names(d)) {
 z <- d[[k]]
 stopifnot(!anyNA(z), !anyDuplicated(z$student_id), length(unique(z$school_id))==39,
           all(z$treated %in% 0:1), all(z$zakaibag %in% 0:1))
 stopifnot(all(z$year==c('1999'=99,'2000'=0,'2001'=1)[k]))
}
keys <- function(z) {t<-unique(z[,c('school_id','treated','pair')]);t<-t[order(t$school_id),];rownames(t)<-NULL;t}
stopifnot(identical(keys(d[[1]]),keys(d[[2]])),identical(keys(d[[2]]),keys(d[[3]])))
school <- function(z, outcomes='zakaibag') {
 a <- aggregate(z[,outcomes,drop=FALSE], z[,c('school_id','treated','pair')], mean)
 a$n <- as.numeric(table(factor(z$school_id,levels=a$school_id))); a[order(a$school_id),]
}
s <- lapply(d,school); a <- s[['2001']]; a$y <- a$zakaibag
for(yr in c('1999','2000')) a[[paste0('h',yr)]] <- s[[yr]]$zakaibag[match(a$school_id,s[[yr]]$school_id)]
b <- school(d[['2001']],c('lagscore','boy')); a$score <- b$lagscore[match(a$school_id,b$school_id)]
a$female <- 1-b$boy[match(a$school_id,b$school_id)]
stopifnot(nrow(a)==39, sum(a$treated)==20, sum(a$pair==7)==3,
 all(table(a$pair[a$pair!=7])==2),all(tapply(a$treated[a$pair!=7],a$pair[a$pair!=7],sum)==1))
# CR2 uses 19 dependence groups. Group 7 merges two original randomization blocks.
# It is only a variance group: never a permutation block or new assignment design.
fit_est <- function(dat,covars=character(),weights=rep(1,nrow(dat)),cluster='pair') {
 for(v in covars) dat[[paste0('c_',v)]] <- dat[[v]]-weighted.mean(dat[[v]],weights)
 form <- if(!length(covars)) y~treated else as.formula(paste('y ~ treated * (',paste(paste0('c_',covars),collapse='+'),')'))
 m <- lm(form,data=dat,weights=weights)
 V <- clubSandwich::vcovCR(m,cluster=dat[[cluster]],type='CR2')
 ct <- clubSandwich::coef_test(m,vcov=V,test='Satterthwaite')
 r <- ct[rownames(ct)=='treated',]
 est <- unname(coef(m)['treated']); se <- as.numeric(r$SE); df <- as.numeric(r$df_Satt)
 c(est=est,se=se,df=df,lo=est-qt(.975,df)*se,hi=est+qt(.975,df)*se,
   p=as.numeric(r$p_Satt),schools=nrow(dat),groups=length(unique(dat[[cluster]])),students=sum(dat$n))
}
results <- rbind(
 raw=fit_est(a), hist00=fit_est(a,'h2000'),hist99=fit_est(a,'h1999'),
 expanded=fit_est(a,c('h2000','score','female')),
 student=fit_est(a,weights=a$n), schoolHC2=fit_est(a,cluster='school_id'))
# Entire original pairs only. Exact sharp-null test over all 2^18 sign assignments.
p <- a[a$pair!=7,]; pd <- vapply(split(p,p$pair),function(g) g$y[g$treated==1]-g$y[g$treated==0],numeric(1))
P <- length(pd); patterns <- 0:(2^P-1)
signs <- vapply(0:(P-1),function(j) 2*as.numeric(bitwAnd(patterns,bitwShiftL(1L,j))!=0)-1,numeric(length(patterns)))
null_stats <- as.vector(signs %*% pd/P)
paired <- c(est=mean(pd),se=sd(pd)/sqrt(P),df=P-1,
 lo=mean(pd)-qt(.975,P-1)*sd(pd)/sqrt(P),hi=mean(pd)+qt(.975,P-1)*sd(pd)/sqrt(P),
 p=2*pt(-abs(mean(pd)/(sd(pd)/sqrt(P))),P-1),
 p_exact=mean(abs(null_stats)>=abs(mean(pd))-1e-12),schools=nrow(p),students=sum(p$n))
# All threshold choices and outcome families are specified here before subgroup fitting.
cutoff <- unname(median(d[['2000']]$lagscore))
z <- d[['2001']]; z$high <- as.integer(z$lagscore>=cutoff)
subsets <- list(girls=z$boy==0,boys=z$boy==1,lower=z$high==0,upper=z$high==1)
subdata <- lapply(subsets,function(index) {
 t <- school(z[index,]); t$y <- t$zakaibag
 t$h2000 <- a$h2000[match(t$school_id,a$school_id)]; t
})
hetero <- t(vapply(subdata,function(t) fit_est(t,'h2000'),results[1,]))
# Formal contrasts use exactly common schools; the outcome is a within-school rate gap.
contrast <- function(first, second) {
 t <- merge(first[,c('school_id','y')], second[,c('school_id','y')],by='school_id',suffixes=c('_1','_0'))
 q <- a[match(t$school_id,a$school_id),]; q$y <- t$y_1-t$y_0
 fit_est(q,'h2000')
}
contrasts <- rbind(gender=contrast(subdata$girls,subdata$boys),achievement=contrast(subdata$upper,subdata$lower))
contrast_holm <- p.adjust(contrasts[,'p'],'holm')
# Three unconditional secondary outcomes, all cohort 2001, all 39 schools.
# att20 is attempts by June 2001; awarded-credit variables are not used.
outcomes <- c('att20','achv_math','achv_hib')
response <- t(vapply(outcomes,function(v) {
 t <- school(z,v); t$y <- t[[v]]; t$h2000 <- a$h2000[match(t$school_id,a$school_id)]
 fit_est(t,'h2000')
},results[1,]))
response_holm <- p.adjust(response[,'p'],'holm')
# Change-score sensitivity uses repeated school cohorts, not student panels.
change <- a; change$y <- a$y-a$h2000
change_est <- fit_est(change)
# Composition and pre-intervention balance diagnostics on equal school means.
balvars <- c('lagscore','boy','educav','educem','m_ahim','ole5')
bal <- school(d[['2000']],balvars)
balance <- t(vapply(balvars,function(v){t<-bal;t$y<-t[[v]];fit_est(t)},results[1,]))
# Leave-one-dependence-group-out (including the merged group) at fixed estimand recipe.
loo <- vapply(sort(unique(a$pair)),function(g) fit_est(a[a$pair!=g,],'h2000')['est'],numeric(1))
zero <- sapply(d[c('2000','2001')],function(t) sum(t$lagscore==0))
ties <- sapply(d[c('2000','2001')],function(t) sum(t$lagscore==cutoff))
# Exact score-cutoff values are not rounded in membership construction.
alt <- z; alt$high <- as.integer(alt$lagscore>=median(alt$lagscore))
alt_upper <- school(alt[alt$high==1,]);alt_upper$y<-alt_upper$zakaibag
alt_upper$h2000<-a$h2000[match(alt_upper$school_id,a$school_id)]
alt_est <- fit_est(alt_upper,'h2000')
# Numeric records are optional audit output, never an input to the analysis.
if(nzchar(audit)) {
 write.csv(results,file.path(audit,'estimates.csv'));write.csv(hetero,file.path(audit,'heterogeneity.csv'))
 write.csv(cbind(contrasts,holm=contrast_holm),file.path(audit,'contrasts.csv'))
 write.csv(cbind(response,holm=response_holm),file.path(audit,'response.csv'))
 write.csv(balance,file.path(audit,'balance.csv'));write.csv(a,file.path(audit,'schools.csv'))
 saveRDS(list(paired=paired,cutoff=cutoff,zero=zero,ties=ties,change=change_est,loo=loo,alt=alt_est),file.path(audit,'checks.rds'))
 capture.output(sessionInfo(),file=file.path(audit,'sessionInfo.txt'))
  # Optional complete scientific-state snapshot for external verification.
  saveRDS(mget(c('d','s','a','b','p','pd','P','patterns','signs','null_stats','paired','cutoff','z','subsets','subdata','hetero','contrasts','contrast_holm','outcomes','response','response_holm','change','change_est','balvars','bal','balance','loo','zero','ties','alt','alt_upper','alt_est','results')),file.path(audit,'scientific_state.rds'))
}
# Grayscale forest plot generated from the estimates, then embedded in DOCX.
plotfile <- file.path(work,'heterogeneity.png')
png(plotfile,width=2280,height=1200,res=300,type='cairo',family='Liberation Serif')
par(mar=c(4.0,7.5,1.0,1.0),mgp=c(2.3,.6,0),las=1,cex=1.05)
x <- rbind(results['hist00',],hetero); yy <- rev(seq_len(nrow(x)))
lims <- range(x[,c('lo','hi')]*100); lims<-c(min(-20,lims[1]),max(40,lims[2]))
plot(x[,'est']*100,yy,xlim=lims,ylim=c(.5,5.5),yaxt='n',ylab='',xlab='Invitation effect (percentage points)',pch=16,cex=1.0,bty='l')
axis(2,at=yy,labels=c(sprintf('Overall (%d schools)',x[1,'schools']),'Girls','Boys','Lower prior score','Higher prior score'),tick=FALSE)
abline(v=0,lty=2,col='gray50');segments(x[,'lo']*100,yy,x[,'hi']*100,yy,lwd=1.4)
points(x[,'est']*100,yy,pch=16);dev.off()
# The report source contains narrative, layout, editable equations and table labels.
source(file.path(script_dir,'report.R'),local=TRUE)
build_report(file.path(output,'Achievement_Awards_Study.docx'))
if(nzchar(audit)) file.copy(plotfile,file.path(audit,'heterogeneity.png'),overwrite=TRUE)
cat('Completed: ',file.path(output,'Achievement_Awards_Study.docx'),'\n',sep='')
cat('Main school-equal ITT (pp): ',100*results['raw','est'],'\n',sep='')
cat('History-adjusted ITT (pp): ',100*results['hist00','est'],'\n',sep='')
unlink(work,recursive=TRUE)
