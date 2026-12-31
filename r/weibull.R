# Step 8 in R - the same Weibull fit as src/reliability.py, to cross-check the result.
#
# beta (shape) < 1: early failures, about 1: random failures, > 1: wear-out.
# eta (scale) = age in days at which 63.2 % of the pumps have failed.
#
# Run from the project folder: Rscript r/weibull.R

library(survival)

pumps <- read.csv("data/clean/pump_lifetimes.csv")

results <- data.frame()
for (g in c("normal", "bad batch")) {
  d <- pumps[pumps$group == g, ]

  # Surv() combines the time with the status: 1 = failed, 0 = still running (censored).
  fit <- survreg(Surv(days, failed) ~ 1, data = d, dist = "weibull")

  # survreg uses other names than most textbooks, so we convert:
  beta <- 1 / fit$scale
  eta <- exp(unname(coef(fit)))
  results <- rbind(results, data.frame(group = g, beta = beta, eta_days = eta))
}

write.csv(results, "data/clean/weibull_r.csv", row.names = FALSE)
print(results)
