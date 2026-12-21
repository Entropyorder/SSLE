#!/usr/bin/env python3
"""Install the self-contained offline R analysis and execute its public CLI."""
import os, pathlib, subprocess
R = r'''
suppressPackageStartupMessages({library(lme4);library(mice);library(broom.mixed);library(jsonlite)})
a<-commandArgs(TRUE); stopifnot(length(a)==2,dir.exists(a[1])); out<-a[2];dir.create(out,recursive=TRUE,showWarnings=FALSE)
writej<-function(x,n) write_json(x,file.path(out,paste0(n,'.json')),auto_unbox=TRUE,pretty=TRUE,na='null',null='null',digits=16)
writec<-function(x,n) write.csv(x,file.path(out,paste0(n,'.csv')),row.names=FALSE,na='')
f<-as.formula('trstprl_rev ~ imm_concern + happy_rev + stflife_rev + sclmeet_rev + distrust_soc + stfeco_rev + hincfel + stfhlth_rev + stfedu_rev + vote_gov + vote_frparty + lrscale + hhinc_std + agea + educ + female + vote_share_fr + socexp + lt_imm_cntry + wgi + gdppc + unemp + (1|cntry)')
vars<-all.vars(f); full<-readRDS(file.path(a[1],'full.rds')); small<-readRDS(file.path(a[1],'data_clean_5pct.rds')); mi<-readRDS(file.path(a[1],'data_imp_5pct.rds'))
stopifnot(inherits(mi,'mids'),mi$m==5)
matlong<-function(M,id,kind) {z<-expand.grid(term=rownames(M),term2=colnames(M),stringsAsFactors=FALSE);z$value<-as.vector(M);z$model<-id;z$kind<-kind;z}
fits<-list(); coefs<-list(); covs<-list(); validations<-list(); sums<-list(); samples<-list(); missing<-list(); selections<-list(); reconstruction<-list(); descriptors<-list()
keycols<-intersect(c('cntry','idno'),Reduce(intersect,list(names(full),names(small),names(mi$data)))); if(length(keycols)<2)keycols<-intersect(c('cntry','agea','female','educ','lrscale','happy_rev','stflife_rev'),Reduce(intersect,list(names(full),names(small),names(mi$data))))
key<-function(d) do.call(paste,c(lapply(d[keycols],as.character),sep=':'))
lineage<-function(d,ref,label) {k<-key(d); r<-key(ref);counts<-table(r); ix<-match(k,r); data.frame(dataset=label,row=rownames(d),key=k,matches=as.integer(ifelse(is.na(counts[k]),0,counts[k])),reference_row=ifelse(is.na(ix),NA,rownames(ref)[ix]),duplicate_source=duplicated(k)|duplicated(k,fromLast=TRUE))}
writec(rbind(lineage(small,full,'small_to_full'),lineage(mi$data,full,'mids_to_full'),lineage(small,mi$data,'small_to_mids')),'lineage')
# Preserve raw imputation metadata as a transparent text record.
capture.output(str(mi[c('call','method','predictorMatrix','visitSequence','iteration','seed','loggedEvents')]),file=file.path(out,'imputation_metadata.txt'))
writej(lapply(c('lme4','mice','broom.mixed','R'),function(p) if(p=='R') R.version.string else paste(p,packageVersion(p))),'versions')
for(j in seq_len(mi$m)) {
 d<-mi$data
 for(v in names(mi$imp)) { imp<-mi$imp[[v]]; if(!is.null(imp)&&nrow(imp)>0) {ix<-match(rownames(imp),rownames(d));stopifnot(!anyNA(ix));d[ix,v]<-imp[,j]}}
 expected<-complete(mi,j)
 for(v in names(d)) {
 eq<- (is.na(d[[v]]) & is.na(expected[[v]])) | (!is.na(d[[v]]) & !is.na(expected[[v]]) & as.character(d[[v]])==as.character(expected[[v]]));eq[is.na(eq)]<-FALSE
 observed<-!mi$where[,v]; changes<-sum(observed & !( (is.na(d[[v]]) & is.na(mi$data[[v]])) | (!is.na(d[[v]]) & !is.na(mi$data[[v]]) & as.character(d[[v]])==as.character(mi$data[[v]]))),na.rm=TRUE)
 reconstruction[[length(reconstruction)+1]]<-data.frame(imputation=j,variable=v,mismatches=sum(!eq),observed_changes=changes,filled=sum(is.na(mi$data[[v]]) & !is.na(d[[v]])),unresolved=sum(is.na(d[[v]])),class=paste(class(d[[v]]),collapse='/'),levels=paste(levels(d[[v]]),collapse='|'))
 }
 stopifnot(isTRUE(all.equal(d,expected,check.attributes=TRUE)))
 assign(paste0('imp',j),d)
}
writec(do.call(rbind,reconstruction),'completion_integrity')
process<-function(d,label,weighted) {
 id<-paste0(label,if(weighted)'_weighted' else '_unweighted')
 keep<-complete.cases(d[,vars]); for(v in vars) if(is.numeric(d[[v]]))keep<-keep & is.finite(d[[v]])
 if(weighted)keep<-keep & is.finite(d$pspwght)&!is.na(d$pspwght)&d$pspwght>0
 selections[[id]]<<-data.frame(model=id,row=rownames(d),selected=keep,key=key(d))
 for(v in vars)missing[[length(missing)+1]]<<-data.frame(model=id,variable=v,missing=sum(is.na(d[[v]])))
 for(stage in c('before','after')) {dd<-if(stage=='before')d else d[keep,,drop=FALSE];for(cc in unique(as.character(dd$cntry))) {ii<-which(as.character(dd$cntry)==cc);ww<-dd$pspwght[ii];ww<-ww[is.finite(ww)];samples[[length(samples)+1]]<<-data.frame(model=id,stage=stage,country=cc,n=length(ii),weight_n=length(ww),weight_sum=sum(ww),weight_min=if(length(ww))min(ww) else NA,weight_max=if(length(ww))max(ww) else NA)}}
 dd<-d[keep,,drop=FALSE];w<-if(weighted)dd$pspwght else rep(1,nrow(dd))
 dd$.precision_weight<-w;fit<-lmer(f,data=dd,weights=.precision_weight,REML=TRUE,control=lmerControl(optimizer='bobyqa',optCtrl=list(maxfun=200000)))
 X<-getME(fit,'X');y<-getME(fit,'y');p<-ncol(X);n<-length(y);b<-fixef(fit);C<-as.matrix(vcov(fit));s2<-sigma(fit)^2;t2<-as.numeric(VarCorr(fit)$cntry[1,1]); groups<-split(seq_len(n),dd$cntry)
 # Sherman-Morrison inverse in each country, never an n by n matrix.
 A<-matrix(0,p,p);xy<-rep(0,p); yy<-0;ld<-0
 for(ii in groups){D<-w[ii]/s2; xx<-X[ii,,drop=FALSE];yx<-y[ii];den<-1+t2*sum(D);sx<-colSums(xx*D);sy<-sum(D*yx)
 A<-A+crossprod(xx,xx*D)-t2/den*tcrossprod(sx);xy<-xy+as.vector(crossprod(xx,D*yx))-t2/den*sx*sy;yy<-yy+sum(D*yx*yx)-t2/den*sy^2;ld<-ld+sum(log(s2/w[ii]))+log1p(t2*sum(D))}
 # Equilibrated solve makes macro-covariate units immaterial.
 sc<-sqrt(diag(A));An<-A/outer(sc,sc);Ci<-solve(An)/outer(sc,sc);bg<-as.vector(Ci%*%xy);quad<-as.numeric(yy-crossprod(xy,bg));ldx<-as.numeric(determinant(An,logarithm=TRUE)$modulus)+2*sum(log(sc));criterion<-ld+ldx+quad+(n-p)*log(2*pi)
 validations[[id]]<<-data.frame(model=id,logdetV=ld,logdetXtViX=ldx,quadratic=quad,constant=(n-p)*log(2*pi),reconstructed_REML=criterion,fit_REML=REMLcrit(fit),criterion_error=criterion-REMLcrit(fit),max_beta_error=max(abs(bg-b)),max_cov_error=max(abs(Ci-C)),tau_zero=t2==0)
 dimnames(Ci)<-dimnames(C)
 covs[[id]]<<-rbind(matlong(C,id,'fit'),matlong(Ci,id,'block_reconstruction'))
 se<-sqrt(diag(C));coefs[[id]]<<-data.frame(model=id,term=names(b),estimate=b,se=se,t=b/se)
 sums[[id]]<<-data.frame(model=id,n=n,countries=length(groups),sigma2=s2,tau2=t2,reml=REMLcrit(fit),dfcom=df.residual(fit),singular=isSingular(fit),convergence=paste(unlist(fit@optinfo$conv),collapse=';'),gradient_max=if(length(fit@optinfo$derivs$gradient))max(abs(fit@optinfo$derivs$gradient)) else NA)
 fits[[id]]<<-fit;descriptors[[id]]<<-list(factors=lapply(dd[vapply(dd,is.factor,logical(1))],levels),contrasts=attr(X,'contrasts'),dropped=attr(X,'col.dropped'))
 invisible(fit)
}
for(w in c(FALSE,TRUE)){process(full,'full',w);process(small,'small',w);for(j in 1:5) process(get(paste0('imp',j)),paste0('imp',j),w)}
writec(do.call(rbind,coefs),'coefficients');writec(do.call(rbind,covs),'covariances');writec(do.call(rbind,sums),'fits');writec(do.call(rbind,validations),'likelihood');writec(do.call(rbind,selections),'selection');writec(do.call(rbind,samples),'country_samples');writec(do.call(rbind,missing),'missingness');writej(descriptors,'coding')
poolrows<-list();poolmat<-list();sourcepool<-list()
for(w in c('unweighted','weighted')) {
 ff<-fits[paste0('imp',1:5,'_',w)];q<-sapply(ff,fixef);U<-Reduce('+',lapply(ff,function(z)as.matrix(vcov(z))))/5;B<-cov(t(q));T<-U+1.2*B;qb<-rowMeans(q);m<-5;dfcom<-min(sapply(ff,df.residual));r<-1.2*diag(B)/diag(U);lambda<-1.2*diag(B)/diag(T);old<-ifelse(lambda==0,Inf,4/lambda^2);obs<-(dfcom+1)/(dfcom+3)*dfcom*(1-lambda);br<-1/(1/old+1/obs)
 for(convention in c('finite','large')) {df<-if(convention=='finite')br else old;se<-sqrt(diag(T));stat<-qb/se;crit<-qt(.975,df);poolrows[[paste(w,convention)]]<-data.frame(model=w,convention=convention,term=names(qb),estimate=qb,se=se,riv=r,lambda=lambda,fmi=(r+2/(df+3))/(r+1),df=ifelse(is.finite(df),df,NA),df_status=ifelse(is.finite(df),'finite','infinite_limit'),dfcom=dfcom,p=2*pt(-abs(stat),df),lower=qb-crit*se,upper=qb+crit*se)}
 poolmat[[w]]<-rbind(matlong(U,w,'U'),matlong(B,w,'B'),matlong(T,w,'T'))
 sourcepool[[w]]<-tryCatch({po<-pool(as.mira(unname(ff)));list(summary=summary(po),pooled=po$pooled,route='mice::pool(as.mira(lmer fits)); broom.mixed extraction; df.residual finite reference recorded')},error=function(e)list(error=conditionMessage(e)))
}
writec(do.call(rbind,poolrows),'pooled');writec(do.call(rbind,poolmat),'pool_covariances');writej(sourcepool,'source_pool')
contrasts<-list();pairs<-list(c('full_weighted','small_weighted'),c('full_unweighted','small_unweighted'),c('small_weighted','small_unweighted'),c('full_weighted','full_unweighted'))
for(pair in pairs){b1<-fixef(fits[[pair[1]]]);b2<-fixef(fits[[pair[2]]]);contrasts[[paste(pair,collapse='_')]]<-data.frame(comparison=paste(pair,collapse=' minus '),term=names(b1),difference=b1-b2)}
for(w in c('weighted','unweighted')){qb<-rowMeans(sapply(fits[paste0('imp',1:5,'_',w)],fixef));contrasts[[w]]<-data.frame(comparison=paste('MI minus small',w),term=names(qb),difference=qb-fixef(fits[[paste0('small_',w)]]))}
writec(do.call(rbind,contrasts),'contrasts')
writej(list(format='CSV tables use explicit model/term/term2 identifiers. Empty numeric cells are null; df_status specifies analytic infinite limits. Variances are squared response units, covariance is coefficient-product units; REML includes (n-p)log(2pi).',files=list.files(out),inputs=tools::md5sum(file.path(a[1],c('full.rds','data_clean_5pct.rds','data_imp_5pct.rds'))),formula=deparse(f),finite_df='minimum df.residual over five completions; Barnard Rubin',large_df='Rubin (m-1)/lambda^2; lambda=0 => infinity'),'manifest')
focal<-do.call(rbind,coefs);focal<-focal[focal$term=='imm_concern',]
capture.output({cat('# Immigration concern and political distrust audit\n\nMcLaren (2012), DOI 10.1017/S0043887112000032, Proposition 1 motivates a positive association. This is the later Kolczynska SCORE country-intercept specification, not the original three-level study. See methods.md sections 3.1–3.4 and protocol.md.\n\n');print(focal);cat('\nUncertainty for complete-case models is represented by SE/t, not causal identification. MI intervals and both df conventions appear in pooled.csv. Weighting uses unnormalized prior precision, residual variance sigma2/pspwght. The full sample and released 5 percent sample are distinct. All fitted completions use the released mids; no new imputation was generated.\n\n');print(do.call(rbind,poolrows)[do.call(rbind,poolrows)$term=='imm_concern',]);cat('\nCovariance pooling preserves all off-diagonals. likelihood.csv independently reconstructs the marginal REML criterion using blockwise Sherman Morrison with (n-p)log(2pi). Country samples, missingness, selections and lineage document sample changes; contrasts are descriptive joint changes, not a causal decomposition.\n\nHistorical package versions and generating imputation code are unavailable. Installed versions are in versions.json. Source pool extraction is in source_pool.json; its dfcom is compared with explicit finite df.residual. Native treatment factor levels and references (first level) are in coding.json. Ambiguous keys are not resolved by row order. Imputation metadata are evidence of the supplied object, not proof of its generating procedure. Observational associations do not establish a causal immigration effect.\n');print(do.call(rbind,sums));print(do.call(rbind,validations))},file=file.path(out,'audit.md'))
scaled_solve<-function(A,b){s<-sqrt(diag(A));solve(A/outer(s,s),b/s)/s}
joint_audit<-list()
for(w in c('weighted','unweighted')){
 ff<-fits[paste0('imp',1:5,'_',w)];Q<-sapply(ff,fixef);Ul<-lapply(ff,function(z)as.matrix(vcov(z)));U<-Reduce('+',Ul)/5;B<-cov(t(Q));T<-U+1.2*B;qb<-rowMeans(Q);scale<-sqrt(diag(U));corr<-U/outer(scale,scale);L<-chol(corr);whiten<-solve(t(L),diag(1/scale));H<-whiten%*%B%*%t(whiten);ee<-eigen((H+t(H))/2,symmetric=TRUE);ev<-ee$values;E<-diag(1/scale)%*%solve(L,ee$vectors);direction<-E[,1];if(direction[which.max(abs(direction))]<0)direction<--direction
 functional<-function(q,u,b,dfc){tt<-u+1.2*b;r<-1.2*b/u;lambda<-1.2*b/tt;old<-if(lambda==0)Inf else 4/lambda^2;obs<-dfc*(dfc+1)/(dfc+3)*(1-lambda);df<-1/(1/old+1/obs);se<-sqrt(tt);list(estimate=q,within=u,between=b,total=tt,df=df,t=q/se,p=2*pt(-abs(q/se),df),lower=q-qt(.975,df)*se,upper=q+qt(.975,df)*se)}
 blocks<-list(individual=c('imm_concern','happy_rev','stflife_rev','sclmeet_rev','distrust_soc','stfeco_rev','hincfel','stfhlth_rev','stfedu_rev','vote_gov1','vote_frparty1','lrscale','hhinc_std','agea','educ','female'),context=c('vote_share_fr','socexp','lt_imm_cntry','wgi','gdppc','unemp'),full=setdiff(rownames(U),'(Intercept)'));bb<-list()
 for(name in names(blocks)){ix<-match(blocks[[name]],rownames(U));stopifnot(!anyNA(ix));mu<-qb[ix];TT<-T[ix,ix,drop=FALSE];k<-length(ix);bb[[name]]<-list(terms=blocks[[name]],wald=as.numeric(crossprod(mu,scaled_solve(TT,mu))),rank=k,asymptotic_p=pchisq(as.numeric(crossprod(mu,scaled_solve(TT,mu))),k,lower.tail=FALSE),lambda_trace=1.2*sum(diag(solve(TT/outer(sqrt(diag(TT)),sqrt(diag(TT))),B[ix,ix,drop=FALSE]/outer(sqrt(diag(TT)),sqrt(diag(TT))))))/k)}
 dfc<-min(sapply(ff,df.residual));leave<-list()
 for(j in 1:5){qq<-Q[,-j,drop=FALSE];uu<-Reduce('+',Ul[-j])/4;bb4<-cov(t(qq));mu<-rowMeans(qq);tt<-uu+1.25*bb4;v<-direction;leave[[j]]<-list(excluded=j,estimate=as.numeric(v%*%mu),within=as.numeric(crossprod(v,uu%*%v)),between=as.numeric(crossprod(v,bb4%*%v)),total=as.numeric(crossprod(v,tt%*%v)),pooled_estimates=as.vector(mu),total_covariance=tt)}
 joint_audit[[w]]<-list(terms=rownames(U),eigenvalues=ev,direction=as.vector(direction),directional=functional(as.numeric(direction%*%qb),as.numeric(crossprod(direction,U%*%direction)),as.numeric(crossprod(direction,B%*%direction)),dfc),blocks=bb,leave_imputation=leave)
}
writej(joint_audit,'joint_mi_audit')

'''
def main():
    p=pathlib.Path('/app/submission');p.mkdir(parents=True,exist_ok=True)
    (p/'analysis.R').write_text(R)
    (p/'run.sh').write_text('#!/bin/sh\nset -eu\nHERE=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)\nexec Rscript "$HERE/analysis.R" "$@"\n')
    os.chmod(p/'run.sh',0o755)
    subprocess.run([str(p/'run.sh'),'/app/environment/data','/app/results'],check=True)
if __name__=='__main__':main()
