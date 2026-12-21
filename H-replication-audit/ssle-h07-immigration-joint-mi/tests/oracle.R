suppressPackageStartupMessages({library(lme4);library(mice);library(broom.mixed);library(jsonlite)})
f<-trstprl_rev ~ imm_concern + happy_rev + stflife_rev + sclmeet_rev + distrust_soc + stfeco_rev + hincfel + stfhlth_rev + stfedu_rev + vote_gov + vote_frparty + lrscale + hhinc_std + agea + educ + female + vote_share_fr + socexp + lt_imm_cntry + wgi + gdppc + unemp + (1|cntry)
a<-commandArgs(TRUE); dir.create(a[1],showWarnings=FALSE,recursive=TRUE)
datasets<-list(full=readRDS('/tests/inputs/full.rds'),small=readRDS('/tests/inputs/data_clean_5pct.rds'));mi<-readRDS('/tests/inputs/data_imp_5pct.rds');for(j in 1:5)datasets[[paste0('imp',j)]]<-complete(mi,j)
cc<-list();vv<-list();ss<-list();fs<-list();sel<-list()
for(label in names(datasets))for(w in c(FALSE,TRUE)){
 d<-datasets[[label]];ok<-complete.cases(d[,all.vars(f)]);for(v in all.vars(f))if(is.numeric(d[[v]]))ok<-ok & is.finite(d[[v]]);if(w)ok<-ok & is.finite(d$pspwght)&d$pspwght>0
 id<-paste0(label,if(w)'_weighted' else '_unweighted');sel[[id]]<-data.frame(model=id,row=rownames(d),selected=ok)
 d<-d[ok,,drop=FALSE];ww<-if(w)d$pspwght else rep(1,nrow(d));z<-lmer(f,d,weights=ww,control=lmerControl(optimizer='bobyqa',optCtrl=list(maxfun=200000)));fs[[id]]<-z;b<-fixef(z);V<-as.matrix(vcov(z));cc[[id]]<-data.frame(model=id,term=names(b),estimate=b,se=sqrt(diag(V)),t=b/sqrt(diag(V)));v<-expand.grid(term=rownames(V),term2=colnames(V),stringsAsFactors=FALSE);v$model<-id;v$value<-as.vector(V);vv[[id]]<-v;ss[[id]]<-data.frame(model=id,n=nobs(z),countries=length(unique(d$cntry)),sigma2=sigma(z)^2,tau2=as.numeric(VarCorr(z)$cntry),reml=REMLcrit(z),dfcom=df.residual(z))
}
for(n in c('cc','vv','ss','sel'))write.csv(do.call(rbind,get(n)),file.path(a[1],paste0(n,'.csv')),row.names=FALSE)
pp<-list();mm<-list()
for(w in c('weighted','unweighted')){
 z<-fs[paste0('imp',1:5,'_',w)];Q<-sapply(z,fixef);U<-Reduce('+',lapply(z,function(x)as.matrix(vcov(x))))/5;B<-cov(t(Q));T<-U+6/5*B;q<-rowMeans(Q);dfc<-min(sapply(z,df.residual));lambda<-6/5*diag(B)/diag(T);old<-4/lambda^2;obs<-dfc*(dfc+1)/(dfc+3)*(1-lambda);br<-old*obs/(old+obs);br[is.infinite(old)]<-obs[is.infinite(old)];r<-6/5*diag(B)/diag(U)
 for(con in c('finite','large')){df<-if(con=='finite')br else old;se<-sqrt(diag(T));pp[[paste(w,con)]]<-data.frame(model=w,convention=con,term=names(q),estimate=q,se=se,riv=r,lambda=lambda,fmi=(r+2/(df+3))/(r+1),df=ifelse(is.finite(df),df,NA),dfcom=dfc,p=2*pt(-abs(q/se),df),lower=q-qt(.975,df)*se,upper=q+qt(.975,df)*se)}
 for(k in c('U','B','T')){M<-get(k);v<-expand.grid(term=rownames(M),term2=colnames(M),stringsAsFactors=FALSE);v$model<-w;v$kind<-k;v$value<-as.vector(M);mm[[paste(w,k)]]<-v}
}
write.csv(do.call(rbind,pp),file.path(a[1],'pp.csv'),row.names=FALSE);write.csv(do.call(rbind,mm),file.path(a[1],'mm.csv'),row.names=FALSE)

# Independent public-input evidence, never candidate-supplied error summaries.
lik<-list();ints<-list();missing<-list();samples<-list();lineages<-list()
for(id in names(fs)) {
 z<-fs[[id]];X<-getME(z,'X');y<-getME(z,'y');w<-weights(z);if(is.null(w))w<-rep(1,length(y))
 sigma2<-sigma(z)^2;tau2<-as.numeric(VarCorr(z)$cntry);g<-getME(z,'flist')[[1]]
 ix<-split(seq_along(y),g);S<-matrix(0,ncol(X),ncol(X));h<-rep(0,ncol(X));yy<-0;logdet<-0
 for(ii in ix) {
  v<-w[ii]/sigma2;A<-X[ii,,drop=FALSE];b<-y[ii];u<-colSums(A*v);vby<-sum(v*b);k<-tau2/(1+tau2*sum(v))
  S<-S+crossprod(A,A*v)-k*outer(u,u);h<-h+drop(crossprod(A,v*b))-k*u*vby;yy<-yy+sum(v*b*b)-k*vby*vby
  logdet<-logdet+sum(log(sigma2/w[ii]))+log1p(tau2*sum(v))
 }
 eq<-sqrt(diag(S));M<-S/outer(eq,eq);C<-solve(M)/outer(eq,eq);beta<-drop(C%*%h);quad<-yy-sum(h*beta)
 ldx<-as.numeric(determinant(M,logarithm=TRUE)$modulus)+2*sum(log(eq));constant<-(length(y)-ncol(X))*log(2*pi)
 lik[[id]]<-data.frame(model=id,logdetV=logdet,logdetXtViX=ldx,quadratic=quad,constant=constant,reconstructed_REML=logdet+ldx+quad+constant,fit_REML=REMLcrit(z))
}
write.csv(do.call(rbind,lik),file.path(a[1],'lik.csv'),row.names=FALSE)
for(j in 1:5) {
 completed<-complete(mi,j)
 for(v in names(mi$data)) {
  old<-mi$data[[v]];fresh<-completed[[v]];obs<-!mi$where[,v]
  changed<-!(is.na(old)&is.na(fresh)) & (is.na(old)|is.na(fresh)|as.character(old)!=as.character(fresh));changed[is.na(changed)]<-FALSE
  ints[[paste(j,v)]]<-data.frame(imputation=j,variable=v,mismatches=0,observed_changes=sum(obs&changed),filled=sum(is.na(old)&!is.na(fresh)),unresolved=sum(is.na(fresh)))
 }
}
write.csv(do.call(rbind,ints),file.path(a[1],'integrity.csv'),row.names=FALSE)
# Pairwise coefficient contrasts are independently derived from fresh fits.
contr<-list();pairs<-list(c('full_weighted','small_weighted'),c('full_unweighted','small_unweighted'),c('small_weighted','small_unweighted'),c('full_weighted','full_unweighted'))
for(pair in pairs){q<-fixef(fs[[pair[1]]])-fixef(fs[[pair[2]]]);contr[[paste(pair,collapse='_')]]<-data.frame(comparison=paste(pair,collapse=' minus '),term=names(q),difference=q)}
for(w in c('weighted','unweighted')){q<-rowMeans(sapply(fs[paste0('imp',1:5,'_',w)],fixef))-fixef(fs[[paste0('small_',w)]]);contr[[w]]<-data.frame(comparison=paste('MI minus small',w),term=names(q),difference=q)}
write.csv(do.call(rbind,contr),file.path(a[1],'contrasts.csv'),row.names=FALSE)
