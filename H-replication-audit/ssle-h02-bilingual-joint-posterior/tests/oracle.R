marginal_expected<-function(f){
 X<-getME(f,'X');y<-getME(f,'y');fl<-getME(f,'flist');ci<-as.character(fl[[which(names(fl)=='country_id')]]);si<-as.character(fl[[which(grepl(':',names(fl),fixed=TRUE))]]);v<-as.data.frame(VarCorr(f));vc<-v$vcov[v$grp=='country_id'];vs<-v$vcov[grepl(':',v$grp,fixed=TRUE)];ve<-sigma(f)^2;ledger<-list()
 for(c in sort(unique(ci))){
  ix<-which(ci==c);A<-cbind(X[ix,,drop=FALSE],y[ix]);school<-factor(si[ix]);Z<-cbind(1,model.matrix(~school-1));vars<-c(vc,rep(vs,ncol(Z)-1));K<-diag(1/vars)+crossprod(Z)/ve;ZA<-crossprod(Z,A);S<-crossprod(A)/ve-crossprod(ZA,solve(K,ZA))/ve^2;ld<-length(ix)*log(ve)+sum(log(vars))+as.numeric(determinant(K,logarithm=TRUE)$modulus)
  ledger[[c]]<-list(country=c,n=length(ix),Sxx=S[1:7,1:7],Sxy=S[1:7,8],Syy=S[8,8],logdet=ld)
 }
 summarize<-function(ll){H<-Reduce('+',lapply(ll,function(a)a$Sxx));b<-Reduce('+',lapply(ll,function(a)a$Sxy));ss<-sum(sapply(ll,function(a)a$Syy));ld<-sum(sapply(ll,function(a)a$logdet));N<-sum(sapply(ll,function(a)a$n));rr<-chol(H);B<-chol2inv(rr);beta<-solve(H,b);ldH<-2*sum(log(diag(rr)));list(n=N,beta=as.vector(beta),covariance=B,logdetV=ld,logdetInformation=ldH,quadratic=ss-sum(beta*b),REML=-.5*((N-7)*log(2*pi)+ld+ldH+ss-sum(beta*b)))}
 dat<-model.frame(f);refits<-list();predictions<-list()
 for(country in sort(unique(as.character(dat$country_id)))){
  dd<-droplevels(dat[as.character(dat$country_id)!=country,,drop=FALSE]);z<-update(f,data=dd,control=lmerControl(optimizer='bobyqa',optCtrl=list(maxfun=200000)));tt<-coef(summary(z));v<-as.data.frame(VarCorr(z))
  held<-as.character(dat$country_id)==country
  predictions[[length(predictions)+1]]<-list(excluded_country=country,row_ids=rownames(dat)[held],schools=as.character(dat$school_id[held]),X=getME(f,'X')[held,,drop=FALSE],y=getME(f,'y')[held],beta=as.vector(fixef(z)),covariance=as.matrix(vcov(z)),variance=as.list(setNames(v$vcov,v$grp)))
  refits[[length(refits)+1]]<-list(excluded_country=country,n=nobs(z),beta=as.vector(fixef(z)),covariance=as.matrix(vcov(z)),logLik=as.numeric(logLik(z)),focal_df=unname(tt[2,3]),focal_p=unname(tt[2,5]),variance=as.list(setNames(v$vcov,v$grp)),singular=isSingular(z))
 }
 list(ledger=unname(ledger),full=summarize(ledger),deleted=lapply(names(ledger),function(c)c(list(excluded_country=c),summarize(ledger[names(ledger)!=c]))),refitted=refits,held_prediction=predictions)
}

suppressPackageStartupMessages({library(lmerTest);library(jsonlite)})
d<-readRDS('/tests/inputs/replication.rds');d$idx<-seq_len(nrow(d));ans<-list()
for(b in c('literal','intended'))for(s in c('composite','writing','reading','listening')){
 a<-d; a$B<-if(b=='literal')ifelse(a$I03_ST_A_S26A==1,0,1)else ifelse(a$I03_ST_A_S26A==1,0,ifelse(a$I03_ST_A_S26A %in% 2:3,1,NA))
 if(s=='composite')a<-a[!is.na(a$B),]
 a<-subset(a,I03_ST_A_S27B==0)
 skill<-sapply(c('_WRIT_C','_READ','_LIST'),function(t)Reduce('+',a[paste0('PV',1:5,t)])/5)
 a$Y<-if(s=='composite')rowMeans(skill,na.rm=TRUE)else skill[,match(s,c('writing','reading','listening'))]
 a$C<-match(a$SQt21i01,c('0-10 books','11-25 books','26-100 books','101-200 books','201-500 books','More than 500 books'))-1
 w<-a[c('FSW_WRIT_TR','FSW_READ_TR','FSW_LIST_TR')]>0
 eligible<-if(s=='composite')apply(w,1,function(v)any(v))else w[,match(s,c('writing','reading','listening'))]
 a<-a[which(eligible),]; constants<-lapply(a[c('I08_ST_A_S02A','HISEI','PARED','C')],function(v)c(mean=mean(v,na.rm=TRUE),sd=sd(v,na.rm=TRUE)))
 a$A<-as.numeric(scale(a$I08_ST_A_S02A,scale=FALSE));a$H<-as.numeric(scale(a$HISEI,scale=FALSE));a$P<-as.numeric(scale(a$PARED));a$C<-as.numeric(scale(a$C));a$S<-factor(a$SQt01i01)
 a<-a[complete.cases(a[c('Y','B','A','H','P','C','S','country_id','school_id')]),];a$S<-droplevels(a$S)
 f<-lmer(Y~B+S+A+H+P+C+(1|country_id)+(1|country_id:school_id),a,REML=TRUE,control=lmerControl(optimizer='bobyqa',optCtrl=list(maxfun=200000)))
 t<-coef(summary(f));X<-getME(f,'X');v<-as.data.frame(VarCorr(f));vf<-var(as.vector(X%*%fixef(f)));vv<-setNames(v$vcov,v$grp);total<-vf+sum(v$vcov)
 vv<-as.list(vv)
 posterior_design<-list(X=unname(split(X,row(X))),y=as.vector(getME(f,'y')),countries=as.character(model.frame(f)$country_id),schools=as.character(model.frame(f)$school_id),row_ids=rownames(model.frame(f)))
 ans[[paste(b,s,sep='_')]]<-list(posterior_design=posterior_design,terms=ifelse(rownames(t)=='B','bilingual',ifelse(rownames(t)=='A','z_I08_ST_A_S02A',ifelse(rownames(t)=='H','z_HISEI',ifelse(rownames(t)=='P','z_PARED',ifelse(rownames(t)=='C','z_books',sub('^S','sex',rownames(t))))))),rows=a$idx,coef=unname(t[,1]),se=unname(t[,2]),df=unname(t[,3]),p=unname(t[,5]),standardized=unname(t[,1]*apply(X,2,sd)/sd(a$Y)),standardized_se=unname(t[,2]*apply(X,2,sd)/sd(a$Y)),variance=vv,logLik=as.numeric(logLik(f)),r2=c(vf/total,(vf+sum(v$vcov[v$grp!='Residual']))/total),outcome=c(mean(a$Y),sd(a$Y)),constants=constants,marginal=marginal_expected(f))
}
for(key in names(ans)){ans[[key]]$held_prediction<-ans[[key]]$marginal$held_prediction;ans[[key]]$marginal$held_prediction<-NULL}
write_json(ans,'/tests/oracle.json',digits=16,auto_unbox=TRUE)

