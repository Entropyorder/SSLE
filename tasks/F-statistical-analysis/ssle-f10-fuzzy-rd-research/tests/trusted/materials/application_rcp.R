#######################################################################
##################### Empirical Application for #######################
## "Bias- Aware Inference in Fuzzy Regression Discontinuity Designs"###
################## Claudia Noack and Christoph Rothe ##################
#######################################################################

rm(list = ls())
set.seed(12345)

# Set working direction; change manually if you are not using RStudio
setwd(dirname(rstudioapi::getActiveDocumentContext()$path))


## Required Libraries
require("sandwich")
require("rdrobust")
require("RDHonest")

## Load Data 
dirname(getwd())
load(file="./rcp.rda")

# Set up basic variables 
X=rcp$elig_year
x.sort=order(X)
y=log(rcp$c[x.sort]); d=as.numeric(rcp$retired[x.sort]); x=X[x.sort]
z=as.numeric(x>=0)


##############################################################
####################### Figure 1 #############################
##############################################################

# Create auxiliary variables for figure 
x.unique=sort(unique(x))
y.mean= sapply(x.unique, function(c) mean(y[x==c]))
pvalue= sapply(x.unique,function(c) length(y[x==c]))
d.mean =sapply(x.unique, function(c) mean(d[x==c]))

# Create bottom panel of Figure 1
tikzDevice::tikz("applicationfraction.tex", width =6, height =4)
par(mfrow=c(1,1), las=1, mar = c(4, 3,2 , 1))
plot(x.unique,d.mean,
     cex =sqrt(pvalue)/20, pch=20, ylab="", 
     main="Proportion of retired individuals", xlab="Years to/from eligibility",
     axes = FALSE, col="black", cex.lab=1.3 , cex.axis=1.3, cex.main=1.3)
abline(v=0, lty=2, col="black")
axis(side=1, at=c(seq(-50,60,10)), cex=1.3 )
axis(side=2, at=seq(-0.2,1.1,0.2), cex=1.3)
dev.off()

# Create top panel of Figure 1
tikzDevice::tikz("applicationmean.tex", width =6, height =4)
par(mfrow=c(1,1), las=1, mar = c(4, 3,2 , 1))
plot(x.unique, y.mean, pch=20, col="black",
     xlab="Years to/from eligibility", cex =sqrt(pvalue)/20, axes = FALSE,
     ylab="",  main="Average log total household consumption",
     cex.lab=1.3 , cex.axis=1.3, cex.main=1.3) 
abline(v=0, lty=2, col="black")
axis(side=1, at=c(seq(-50,60,10)), cex=1.3 )
axis(side=2, at=seq(9,10, .2), cex=1.3)#, labels =seq(0,14, 2))
dev.off()

############################################################
######################## Table 2 ###########################
############################################################

### 4th order polynomial estimates 
ivreg1=AER::ivreg(y~d+x+I(x^2)+I(x^3)+I(x^4)|z+x+I(x^2)+I(x^3)+I(x^4))
ivreg1.se=sqrt(sandwich::vcovHC(ivreg1, type="HC0")[2,2])
ols1=list(coef=ivreg1$coefficients[2], CI.hl= qnorm(0.975)*ivreg1.se)

## Linear regression estimates
ivreg2=AER::ivreg(y~d+I((1-z)*x)+I(z*x)|z+I((1-z)*x)+I(z*x))
ivreg2.se=sqrt(sandwich::vcovHC(ivreg2, type="HC0")[2,2])
ols2=list(coef=ivreg2$coef[2],  CI.hl=qnorm(0.975)*ivreg2.se)

## Robust bias correction estimates
reg.rdrobust=rdrobust::rdrobust(y,x,c=0, fuzzy=d)
rdrobust=list(coef =  mean(reg.rdrobust$ci[3,]),
              CI.hl =  diff(reg.rdrobust$ci[3,])/2)


## Anderson-Rubin Bias-Aware estimates
ds <- RDHonest:::NPRData(data.frame(Y = y, D = d, X = x), cutoff = 0, class = "FRD")
rot1 <- RDHonest:::NPR_MROT.fit(ds)
rot2=4*c(max(abs(coef(lm(y~x+I(x^2)+I(x>=0)+I((x>=0)*x)+I((x>=0)*(x^2))))[c(3,6)])),
         max(abs(coef(lm(d~x+I(x^2)+I(x>=0)+I((x>=0)*x)+I((x>=0)*(x^2))))[c(3,6)])))


rdhonest.function <- function(M){
  
  cs.rdhonest.function=function(cl,l){
    temp <- RDHonest:: RDHonest((y-cl*d)~x, cutoff=0,  M=c(M[1]+abs(cl)*M[2]),
                                se.method = "nn", opt.criterion="FLCI")
    
    return(ifelse(l==1, temp$coef$conf.low, temp$coef$conf.high))}
  
  
  temp=if((cs.rdhonest.function(-max(y),1)*cs.rdhonest.function(max(y),1))<0 &
          (cs.rdhonest.function(-max(y),2)*cs.rdhonest.function(max(y),2))<0){
    list(CI1=stats::uniroot(function(cl){cs.rdhonest.function(cl,1)},
                            c(-max(y),max(y)))$root,
         CI2=stats::uniroot(function(cl) cs.rdhonest.function(cl,2),
                            c(-max(y),max(y)))$root)
  }else list(coef=0, CI1=-Inf,CI2=Inf)
  
  ba=list(coef=mean(c(temp$CI1, temp$CI2)),
          CI.hl=diff(c(temp$CI1, temp$CI2))/2)
  
  return(ba)}

ba.ar1   <- rdhonest.function(rot1)
ba.ar2   <- rdhonest.function(rot2)

# Delta-Method Estimates
rdhonest.dm.function <- function(M){
  ba.dm  <- RDHonest::RDHonest(y~d|x, opt.criterion = "FLCI", M=M, cutoff=0)
  ba.dm  <- RDHonest::RDHonest(y~d|x, opt.criterion = "FLCI", M=M, cutoff=0,
                               T0=as.numeric(ba.dm$coef$estimate))
  
  return(list(coef=ba.dm$coef$estimate, 
              CI.hl=(ba.dm$coef$conf.high-ba.dm$coef$conf.low)/2))
}

ba.dm1  <- rdhonest.dm.function(rot1)
ba.dm2  <- rdhonest.dm.function(rot2)


optrdd.function <- function(M){
  
  cs.optrdd.function=function(cl,l){
    temp <- optrdd::optrdd(X=x, Y=(y-cl*d), W=as.numeric(x>=0),
                           max.second.derivative=as.numeric(M%*%c(1, abs(cl))),
                           optimizer = c("auto"),
                           estimation.point = 0)
    return(as.numeric(temp$tau.hat+(-1)^l*temp$tau.plusminus))}
  
  
  temp=if((cs.optrdd.function(-max(y),1)*cs.optrdd.function(max(y),1))<0 &
          (cs.optrdd.function(-max(y),2)*cs.optrdd.function(max(y),2))<0){
    list(CI1=stats::uniroot(function(cl){cs.optrdd.function(cl,1)},
                            c(-max(y),max(y)))$root,
         CI2=stats::uniroot(function(cl) cs.optrdd.function(cl,2),
                            c(-max(y),max(y)))$root)
  }else list(coef=0, CI1=-Inf,CI2=Inf)
  
  ba=list(coef=mean(c(temp$CI1, temp$CI2)),
          CI.hl=diff(c(temp$CI1, temp$CI2))/2)
  
  return(ba)}

opt.ar1   <- optrdd.function(rot1)
opt.ar2   <- optrdd.function(rot2)



# Delta-Method Estimates
optrdd.dm.function <- function(M){
  reg.Y=optrdd::optrdd(X=x, Y=y, W=as.numeric(x>=0),
                       max.second.derivative=M[1],
                       optimizer = c("auto"),
                       estimation.point = 0)$tau.hat 
  
  reg.D=optrdd::optrdd(X=x, Y=d, W=as.numeric(x>=0),
                       max.second.derivative=M[2], 
                       optimizer = c("auto"),
                       estimation.point = 0)$tau.hat 
  
  # Second Stage
  reg=optrdd::optrdd(X=x, Y=(y-reg.Y/reg.D*d)/reg.D, W=as.numeric(x>=0),
                     max.second.derivative=(M[2]+abs(reg.Y/reg.D)*M[1])/abs(reg.D),
                     optimizer = c("auto"),
                     estimation.point = 0) 
  
  reg=optrdd::optrdd(X=x, Y=(y-reg$tau.hat*d)/reg.D, W=as.numeric(x>=0),
                     max.second.derivative=(M[2]+abs(reg$tau.hat)*M[1])/abs(reg.D),
                     optimizer = c("auto"),
                     estimation.point = 0) 
  
  return(list(coef=reg$tau.hat, CI.hl=reg$tau.plusminus))}

opt.dm1  <- optrdd.dm.function(rot1)
opt.dm2  <- optrdd.dm.function(rot2)



## Summarize Results 
n=length(y)
dig=3
result_list=list(lapply(ba.ar1,round,dig),
                 lapply(ba.dm1, round, dig),
                 lapply(ba.ar2,round,dig),
                 lapply(ba.dm2, round, dig),
                 lapply(rdrobust,round,dig),
                 lapply(ols2,round,dig),
                 lapply(ols1,round,dig),
                 lapply(opt.ar1,round,dig),
                 lapply(opt.dm1, round, dig),
                 lapply(opt.ar2,round,dig),
                 lapply(opt.dm2, round, dig))

results=do.call("rbind",result_list)

rot1=round(rot1,dig); rot2=round(rot2,dig)

names=c(paste("Bias-aware AR CS - My=", rot1[1], ", Mt=", rot1[2], sep=""),
        paste("Bias-aware DM CS - My=", rot1[1], ", Mt=", rot1[2], sep=""), 
        paste("Bias-aware AR CS - My=", rot2[1], ", Mt=", rot2[2], sep=""),
        paste("Bias-aware DM CS - My=", rot2[1], ", Mt=", rot2[2], sep=""), 
        "RBC DM CI", "Global Linear with DM CI", "Global Polynomial with DM CI",
        paste("Optimized AR CS - My=", rot1[1], ", Mt=", rot1[2], sep=""),
        paste("Optimized DM CS - My=", rot1[1], ", Mt=", rot1[2], sep=""), 
        paste("Optimized AR CS - My=", rot2[1], ", Mt=", rot2[2], sep=""),
        paste("Optimized DM CS - My=", rot2[1], ", Mt=", rot2[2], sep=""))

rownames(results)=names

# Create number for Tables 1 and S.3
print(xtable::xtable(as.matrix(results), digits = 3, booktabs=TRUE), file="applicationest.tex")