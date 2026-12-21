library(lmerTest); library(jsonlite)
a<-commandArgs(TRUE);d<-read.csv(file.path(a[1],'data/sandra_replicate.csv'),na.strings=c('NA',''));d$SubjectID<-factor(d$SubjectID); d$hireward<-d$rewardlevel-1;d$lowreward<-d$rewardlevel+1
out<-list(); scaling<-lapply(d[c('logRT','NFC','Stroopindex','IMI','BAS')],function(v)list(center=mean(v,na.rm=T),sd=sd(v,na.rm=T),n=sum(!is.na(v))))
fitone<-function(id,x,rt,bas=F,r='rewardlevel',opt='nlminbwrap',maxfun=F,audit=F){
 data<-if(audit)d[which(d$accuracy==1),] else d
 f<-as.formula(paste(if(rt)'scale(logRT)' else 'accuracy','~',paste0(x,'*trial*',r),if(bas)'+scale(BAS)*trial*rewardlevel' else '', '+blocknumber+(1|SubjectID)'))
 ctrl<-if(opt=='default')glmerControl() else glmerControl(optimizer=opt,optCtrl=if(maxfun)list(maxfun=100000) else list())
 m<-tryCatch(if(rt)lmer(f,data=data,subset=accuracy==1) else glmer(f,data=data,family=binomial,control=ctrl),error=function(e)e)
 if(inherits(m,'error')){out[[id]]<<-list(status='failed');return()}
 b<-fixef(m);v<-as.matrix(vcov(m));ss<-coef(summary(m)); terms<-names(b); rows<-as.integer(rownames(model.frame(m)))
 coefficients<-setNames(lapply(seq_along(b),function(i)list(estimate=b[[i]],se=ss[i,2],statistic=ss[i,if(rt)4 else 3],df=if(rt)ss[i,3] else NULL,p=ss[i,ncol(ss)],lower=b[[i]]-qnorm(.975)*ss[i,2],upper=b[[i]]+qnorm(.975)*ss[i,2])),terms)
 covar<-setNames(lapply(seq_len(nrow(v)),function(i)as.list(v[i,])),terms)
 contrasts<-list()
 if(grepl('^scale',x)&&!bas&&!audit){
 # Compute contrast by design-matrix rows rather than symbolic coefficient manipulation.
 points<-expand.grid(m=c(-1,1),trial=c(-1,1),rewardlevel=c(-1,1));points$blocknumber<-0
 z<-matrix(0,nrow(points),length(b),dimnames=list(NULL,terms))
 for(i in seq_len(nrow(points)))for(j in seq_along(terms)) {parts<-strsplit(terms[j],':',fixed=T)[[1]]; z[i,j]<-prod(sapply(parts,function(t)if(t=='(Intercept)')1 else if(t==x)points$m[i] else if(t=='trial')points$trial[i] else if(t=='rewardlevel')points$rewardlevel[i] else 0))}
 summarize<-function(w){est<-sum(w*b);se<-sqrt(drop(w%*%v%*%w));list(estimate=est,se=se,lower=est-qnorm(.975)*se,upper=est+qnorm(.975)*se)}
 for(k in c(-1,1)){label<-if(k<0)'low' else 'high';w<-list();for(rr in c(-1,1)){u<-z[points$m==k&points$trial==1&points$rewardlevel==rr,]-z[points$m==k&points$trial== -1&points$rewardlevel==rr,];w[[as.character(rr)]]<-u;contrasts[[paste0(label,if(rr<0)'_low' else '_high')]]<-summarize(u)};contrasts[[paste0(label,'_difference')]]<-summarize(w[['1']]-w[['-1']])}
 }
 out[[id]]<<-list(status='ok',rows=rows,n=length(rows),subjects=length(unique(d$SubjectID[rows])),coefficients=coefficients,covariance=covar,logLik=as.numeric(logLik(m)),random_variance=as.numeric(VarCorr(m)$SubjectID[1]),residual_variance=if(rt)sigma(m)^2 else NULL,contrasts=contrasts,cells=as.list(table(paste(d$accuracy[rows],d$trial[rows],d$rewardlevel[rows],sep='/'))))
}
for(x in c('NFC','Stroopindex','IMI'))for(rt in c(T,F))fitone(paste0(if(rt)'rt_' else 'acc_',x),paste0('scale(',x,')'),rt,maxfun=!rt&&x=='IMI')
for(x in c('NFC','Stroopindex'))for(rt in c(T,F))fitone(paste0(if(rt)'rt_' else 'acc_',x,'_BAS'),paste0('scale(',x,')'),rt,bas=T,maxfun=!rt)
for(x in c('HiNFC','LoNFC','HiStroopindex','LoStroopindex'))for(rt in c(T,F))fitone(paste0(if(rt)'rt_' else 'acc_',x),x,rt)
for(x in c('HiNFC','LoNFC'))for(r in c('hireward','lowreward'))fitone(paste0('rt_',x,'_',r),x,T,r=r)
fitone('acc_NFC_default','scale(NFC)',F,opt='default');fitone('acc_NFC_bobyqa','scale(NFC)',F,opt='bobyqa',maxfun=T)
for(x in c('NFC','Stroopindex','IMI'))fitone(paste0('rt_',x,'_correctscale'),paste0('scale(',x,')'),T,audit=T)
write_json(list(models=out,scaling=scaling),a[2],auto_unbox=T,digits=16,null='null')
