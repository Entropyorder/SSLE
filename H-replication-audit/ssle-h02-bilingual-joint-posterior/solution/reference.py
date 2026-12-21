import pathlib, subprocess, sys
R = r'''
suppressPackageStartupMessages({library(lme4);library(lmerTest);library(jsonlite)})
a<-commandArgs(TRUE); d<-readRDS(file.path(a[1],'data','replication.rds')); out<-a[2];dir.create(out,recursive=TRUE,showWarnings=FALSE)
d$row_id<-seq_len(nrow(d)); results<-list(); fits<-list()
for(branch in c('literal','intended')) for(skill in c('composite','writing','reading','listening')) {
 x<-d; code<-x$I03_ST_A_S26A
 x$bilingual<-if(branch=='literal') ifelse(code==(2|3),0,1) else ifelse(code==1,0,ifelse(code %in% c(2,3),1,NA))
 counts<-c(input=nrow(x)); if(skill=='composite') x<-x[!is.na(x$bilingual),];counts<-c(counts,language=nrow(x))
 x<-subset(x,I03_ST_A_S27B==0);counts<-c(counts,home=nrow(x))
 x$writing<-rowMeans(x[paste0('PV',1:5,'_WRIT_C')]);x$reading<-rowMeans(x[paste0('PV',1:5,'_READ')]);x$listening<-rowMeans(x[paste0('PV',1:5,'_LIST')])
 x$composite<-rowMeans(x[c('writing','reading','listening')],na.rm=TRUE)
 x$books<-match(x$SQt21i01,c('0-10 books','11-25 books','26-100 books','101-200 books','201-500 books','More than 500 books'))-1
 keep<-if(skill=='composite') with(x,FSW_WRIT_TR>0|FSW_READ_TR>0|FSW_LIST_TR>0) else x[[switch(skill,writing='FSW_WRIT_TR',reading='FSW_READ_TR',listening='FSW_LIST_TR')]]>0
 x<-x[which(keep),];counts<-c(counts,weight=nrow(x))
 constants<-list(); for(n in c('I08_ST_A_S02A','HISEI','PARED','books')) { constants[[n]]<-c(mean=mean(x[[n]],na.rm=TRUE),sd=sd(x[[n]],na.rm=TRUE));x[[paste0('z_',n)]]<-as.numeric(scale(x[[n]],scale=n %in% c('PARED','books'))) }
 x$y<-x[[skill]]; x$sex<-factor(x$SQt01i01)
 vars<-c('y','bilingual','sex','z_I08_ST_A_S02A','z_HISEI','z_PARED','z_books','country_id','school_id')
 missing<-sapply(x[vars],function(v)sum(is.na(v))); x<-x[complete.cases(x[vars]),];x$sex<-droplevels(x$sex);counts<-c(counts,complete=nrow(x))
 warns<-character(); f<-withCallingHandlers(lmerTest::lmer(y~bilingual+sex+z_I08_ST_A_S02A+z_HISEI+z_PARED+z_books+(1|country_id/school_id),data=x,REML=TRUE,control=lmerControl(optimizer='bobyqa',optCtrl=list(maxfun=200000))),warning=function(w){warns<<-c(warns,conditionMessage(w));invokeRestart('muffleWarning')})
 X<-getME(f,'X');y<-getME(f,'y'); tab<-coef(summary(f)); mult<-apply(X,2,sd)/sd(y);v<-as.data.frame(VarCorr(f)); vf<-var(as.vector(X%*%fixef(f))); total<-vf+sum(v$vcov)
 fixed<-data.frame(term=rownames(tab),estimate=tab[,1],se=tab[,2],df=tab[,3],t=tab[,4],p=tab[,5],standardized=tab[,1]*mult,standardized_se=tab[,2]*mult,lower=tab[,1]-qnorm(.975)*tab[,2],upper=tab[,1]+qnorm(.975)*tab[,2],row.names=NULL)
 id<-paste(branch,skill,sep='_'); fits[[id]]<-f
 results[[id]]<-list(branch=branch,model=skill,N=nrow(x),rows=x$row_id,exclusion_counts=counts,missingness=missing,constants=constants,levels=levels(x$sex),factor_frequencies=table(x$sex),language_codes=table(d$I03_ST_A_S26A,useNA='ifany'),availability=table(paste(!is.na(x$writing),!is.na(x$reading),!is.na(x$listening))),fixed=fixed,variances=v,logLik=as.numeric(logLik(f)),REML=REMLcrit(f),r2=c(marginal=vf/total,conditional=(vf+sum(v$vcov[v$grp!='Residual']))/total),outcome=c(mean=mean(y),sd=sd(y)),design=list(names=colnames(X),mean=colMeans(X),sd=apply(X,2,sd)),countries=length(unique(x$country_id)),schools=length(unique(interaction(x$country_id,x$school_id))),diagnostics=list(optimizer='bobyqa',maxfun=200000,code=f@optinfo$conv,gradient=f@optinfo$derivs$gradient,singular=isSingular(f),warnings=warns),inference=list(method='lmerTest Satterthwaite',parameterization='theta relative Cholesky and residual sigma',parameter_covariance=f@vcov_varpar,variance_derivatives=f@Jac_list))
}
differences<-lapply(c('composite','writing','reading','listening'),function(s){l<-results[[paste0('literal_',s)]];i<-results[[paste0('intended_',s)]]; ix<-intersect(l$rows,i$rows);list(model=s,N=i$N-l$N,common_N=length(ix),same_rows=identical(sort(l$rows),sort(i$rows)),focal_estimate=i$fixed$estimate[2]-l$fixed$estimate[2],focal_se=i$fixed$se[2]-l$fixed$se[2],focal_df=i$fixed$df[2]-l$fixed$df[2],focal_p=i$fixed$p[2]-l$fixed$p[2],variance=i$variances$vcov-l$variances$vcov,r2=i$r2-l$r2)})
clean<-function(z) { if(inherits(z,'table')) return(as.data.frame(z)); if(is.list(z)&&!is.data.frame(z)) return(lapply(z,clean)); z }
write_json(clean(list(models=results,differences=differences)),file.path(out,'results.json'),pretty=TRUE,auto_unbox=TRUE,na='null',digits=16)
report<-c('# ESLC reproduction audit','The original paper Hypothesis 1a and Table 3 Model B concern ELEMENT, not this ESLC cohort. The claim is conditional and observational, not a causal effect.','Script line 12 compares with (2 | 3), which evaluates to TRUE, numerically 1: code 1 maps to 0; any other nonmissing code maps to 1. NA stays NA. Intended codes are 1 versus 2/3; other codes are excluded.','Script lines 22–25 average five plausible values with missing propagation and then available skills. Lines 39–54 select positive weights and scale before complete cases; lines 69,132,136,140 specify the models. No weights enter the likelihood. R squared uses sample variance (n-1). Wald intervals are normal, focal inference uses lmerTest numerical Satterthwaite with covariance and Jacobians exported.','Unavailable cognition, German proficiency and individual ELEMENT observations preclude full original-model replication. Scales differ; missingness and unweighted selection limit generalization.')
for(id in names(results)){z<-results[[id]];b<-z$fixed[2,]; report<-c(report,sprintf('%s: N=%d; bilingual slope %.6g, SE %.6g, 95%% interval [%.6g, %.6g], df %.6g, p %.6g. This is %s evidence for a positive conditional association.',id,z$N,b$estimate,b$se,b$lower,b$upper,b$df,b$p,if(b$lower>0)'positive but noncausal' else 'uncertain'))}
for(z in differences)report<-c(report,sprintf('%s: intended minus literal N=%d, estimate=%g; common rows=%d. Coding and membership must both be considered.',z$model,z$N,z$focal_estimate,z$common_N))
writeLines(report,file.path(out,'report.md'))
writeLines('results.json: models keyed branch_skill; rows are original one-based RDS indexes. fixed is a coefficient table; variances names lme4 groups, units outcome squared. estimates/SE/intervals retain outcome units. constants use pre-fit observed data; missingness overlaps. inference contains covariance of theta and sigma and coefficient-covariance derivatives. Null represents unavailable numeric values; diagnostics identify singularity. differences are intended minus literal. All variances and SD use sample convention.',file.path(out,'schema.txt'))
marginal_audit<-function(f){
 X<-getME(f,'X');y<-getME(f,'y');fl<-getME(f,'flist');ci<-as.character(fl[[which(names(fl)=='country_id')]]);si<-as.character(fl[[which(grepl(':',names(fl),fixed=TRUE))]]);vv<-as.data.frame(VarCorr(f));vc<-vv$vcov[vv$grp=='country_id'];vs<-vv$vcov[grepl(':',vv$grp,fixed=TRUE)];ve<-sigma(f)^2;ledger<-list()
 for(c in sort(unique(ci))){
  ix<-which(ci==c);A<-cbind(X[ix,,drop=FALSE],y[ix]);schools<-si[ix];BA<-A/ve;bo<-rep(1/ve,length(ix));ld<-0
  for(s in unique(schools)){
   j<-which(schools==s);den<-ve+length(j)*vs;BA[j,]<-BA[j,,drop=FALSE]-matrix(vs/(ve*den)*colSums(A[j,,drop=FALSE]),length(j),ncol(A),byrow=TRUE);bo[j]<-1/den;ld<-ld+(length(j)-1)*log(ve)+log(den)
  }
  invA<-BA-outer(bo,vc*colSums(BA)/(1+vc*sum(bo)));S<-crossprod(A,invA);ledger[[c]]<-list(country=c,n=length(ix),Sxx=S[1:7,1:7],Sxy=S[1:7,8],Syy=S[8,8],logdet=ld+log1p(vc*sum(bo)))
 }
 summarize<-function(ll){H<-Reduce('+',lapply(ll,function(a)a$Sxx));b<-Reduce('+',lapply(ll,function(a)a$Sxy));ss<-sum(sapply(ll,function(a)a$Syy));ld<-sum(sapply(ll,function(a)a$logdet));N<-sum(sapply(ll,function(a)a$n));B<-solve(H);beta<-as.vector(B%*%b);list(n=N,beta=beta,covariance=B,logdetV=ld,logdetInformation=as.numeric(determinant(H,logarithm=TRUE)$modulus),quadratic=ss-sum(beta*b),REML=-.5*((N-7)*log(2*pi)+ld+as.numeric(determinant(H,logarithm=TRUE)$modulus)+ss-sum(beta*b)))}
 all<-summarize(ledger);deleted<-lapply(names(ledger),function(c)c(list(excluded_country=c),summarize(ledger[names(ledger)!=c])))
 list(terms=colnames(X),ledger=unname(ledger),full=all,deleted=deleted)
}
held_country_prediction<-function(original,refit,country){
 dat<-model.frame(original);held<-as.character(dat$country_id)==country
 X<-getME(original,'X')[held,,drop=FALSE];y<-getME(original,'y')[held]
 schools<-as.character(dat$school_id[held]);groups<-split(seq_along(y),schools)
 vv<-as.data.frame(VarCorr(refit));variance<-setNames(vv$vcov,vv$grp)
 country_v<-variance[['country_id']];school_v<-variance[['school_id:country_id']];residual<-variance[['Residual']]
 stopifnot(is.finite(country_v),is.finite(school_v),residual>0)
 C<-as.matrix(vcov(refit));b<-fixef(refit);stopifnot(identical(colnames(X),names(b)))
 error<-y-as.numeric(X%*%b);n<-length(y)
 # First integrate each unseen school's random intercept, then country.
 inv_school<-function(M){
  if(is.null(dim(M)))M<-matrix(M,ncol=1)
  answer<-M/residual
  for(ix in groups)answer[ix,]<-M[ix,,drop=FALSE]/residual-school_v/(residual*(residual+length(ix)*school_v))*matrix(colSums(M[ix,,drop=FALSE]),nrow=length(ix),ncol=ncol(M),byrow=TRUE)
  answer
 }
 ones<-rep(1,n);a<-as.vector(inv_school(ones));den<-1+country_v*sum(a)
 inverse_V<-function(M){
  A<-inv_school(M);A-country_v/den*outer(a,colSums(A))
 }
 ldV<-sum(vapply(groups,function(ix)(length(ix)-1)*log(residual)+log(residual+length(ix)*school_v),numeric(1)))+log(den)
 W<-inverse_V(X);r<-as.vector(inverse_V(error));H<-crossprod(X,W)
 L<-t(chol(C));small<-diag(ncol(X))+t(L)%*%H%*%L
 projected<-as.vector(t(L)%*%crossprod(X,r));delta<-as.vector(L%*%solve(small,projected))
 precision_error<-r-as.vector(W%*%delta)
 logdet<-ldV+as.numeric(determinant(small,logarithm=TRUE)$modulus)
 quadratic<-sum(error*precision_error)
 predictive_diagonal<-residual+school_v+country_v+rowSums((X%*%C)*X)
 list(excluded_country=country,row_ids=rownames(dat)[held],schools=schools,n=n,terms=colnames(X),mean=as.vector(X%*%b),variance_diagonal=predictive_diagonal,standardized_error=error/sqrt(predictive_diagonal),precision_error=precision_error,logdet=logdet,quadratic=quadratic,log_density=-.5*(n*log(2*pi)+logdet+quadratic),variance=as.list(variance),beta=as.vector(b),coefficient_covariance=C)
}

held_predictions<-list()
ma<-lapply(fits,marginal_audit)
for(key in names(fits)){
 held_predictions[[key]]<-list()
 f<-fits[[key]];dat<-model.frame(f);countries<-sort(unique(as.character(dat$country_id)));refitted<-list()
 for(country in countries){
  dd<-droplevels(dat[as.character(dat$country_id)!=country,,drop=FALSE]);warn<-character()
  fit<-withCallingHandlers(update(f,data=dd,control=lmerControl(optimizer='bobyqa',optCtrl=list(maxfun=200000))),warning=function(w){warn<<-c(warn,conditionMessage(w));invokeRestart('muffleWarning')})
  held_predictions[[key]][[length(held_predictions[[key]])+1]]<-held_country_prediction(f,fit,country)
  tab<-coef(summary(fit));v<-as.data.frame(VarCorr(fit));rv<-setNames(v$vcov,v$grp)
  refitted[[length(refitted)+1]]<-list(excluded_country=country,n=nobs(fit),beta=as.vector(fixef(fit)),covariance=as.matrix(vcov(fit)),logLik=as.numeric(logLik(fit)),focal_df=unname(tab[2,3]),focal_p=unname(tab[2,5]),variance=as.list(rv),warnings=warn,singular=isSingular(fit))
 }
 ma[[key]]$refitted<-refitted
}
write_json(ma,file.path(out,'marginal_audit.json'),auto_unbox=TRUE,digits=16,na='null')
write_json(held_predictions,file.path(out,'held_country_prediction.json'),auto_unbox=TRUE,digits=16,na='null')


joint_posterior<-list()
for(key in names(fits)) {
 f<-fits[[key]];X<-getME(f,'X');y<-getME(f,'y');dat<-model.frame(f);countries<-as.character(dat$country_id);schools<-as.character(dat$school_id);vv<-as.data.frame(VarCorr(f));vc<-vv$vcov[vv$grp=='country_id'];vs<-vv$vcov[grepl(':',vv$grp,fixed=TRUE)];ve<-sigma(f)^2;beta<-fixef(f);C<-as.matrix(vcov(f));records<-list()
 for(country in sort(unique(countries))) {
  ix<-which(countries==country);sc<-schools[ix];labels<-sort(unique(sc));Z<-cbind(1,sapply(labels,function(k)as.numeric(sc==k)));D<-diag(c(vc,rep(vs,length(labels))));A<-X[ix,,drop=FALSE];yy<-y[ix];n<-length(ix)
  # Inverse school blocks then rank-one country correction.
  W<-cbind(A,yy,Z);B<-W/ve;one<-rep(1/ve,n)
  for(label in labels){j<-which(sc==label);den<-ve+length(j)*vs;B[j,]<-B[j,,drop=FALSE]-matrix(vs/(ve*den)*colSums(W[j,,drop=FALSE]),length(j),ncol(W),byrow=TRUE);one[j]<-1/den}
  invW<-B-vc/(1+vc*sum(one))*outer(one,colSums(B));p<-ncol(A);vX<-invW[,seq_len(p),drop=FALSE];vy<-invW[,p+1];vZ<-invW[,p+1+seq_len(ncol(Z)),drop=FALSE];K<-D%*%crossprod(Z,vX);m<-drop(D%*%crossprod(Z,vy-vX%*%beta));conditional<-D-D%*%crossprod(Z,vZ)%*%D;covariance<-conditional+K%*%C%*%t(K);cross<- -C%*%t(K);second<-m*m+diag(covariance)
  records[[length(records)+1]]<-list(country=country,row_ids=rownames(dat)[ix],schools=sc,random_terms=c(paste0('country:',country),paste0('school:',labels)),random_mean=unname(m),conditional_covariance=unname(conditional),beta_loading=unname(K),random_covariance=unname(covariance),beta_random_covariance=unname(cross),expected_sum_squares=list(country=second[1],school=sum(second[-1])))
 }
 joint_posterior[[key]]<-list(terms=colnames(X),beta_mean=unname(beta),beta_covariance=unname(C),variance=list(country=vc,nested_school=vs,residual=ve),countries=records)
}
write_json(joint_posterior,file.path(out,'joint_random_effects.json'),auto_unbox=TRUE,digits=16,na='null')
cat('\nJoint random-effect audit integrates a flat-prior beta at fixed estimated variances. Conditional random covariance is augmented by beta-loading times beta covariance times transposed loading, with negative beta/random cross covariance. Shared beta uncertainty implies nonzero cross-country posterior covariance despite independent priors. Posterior squared effects include mean squares plus marginal variances, and do not refit variance components or incorporate their uncertainty.\n',file=file.path(out,'report.md'),append=TRUE)

'''
def main():
    root,out=sys.argv[1:3]
    p=pathlib.Path(out);p.mkdir(parents=True,exist_ok=True)
    script=p/'analysis.R';script.write_text(R)
    subprocess.run(['Rscript',str(script),root,out],check=True)
if __name__=='__main__': main()
