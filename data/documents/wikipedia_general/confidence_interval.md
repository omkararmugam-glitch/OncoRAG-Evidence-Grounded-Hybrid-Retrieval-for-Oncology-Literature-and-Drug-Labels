# Confidence interval

> Source: https://en.wikipedia.org/wiki/Confidence_interval
> Text adapted from Wikipedia (CC BY-SA 4.0), cleaned from wikitext for
> the ClinicalRAG demo. Not medical advice.
> Wikipedia revision id: 1376255302
> Curated excerpt: leading sections only, trimmed to ~1300 words.

In frequentist inference, a confidence interval (CI) determines lower and upper bounds likely to contain (in repeated sampling) the true value of an unknown statistical parameter, such as a population mean. Rather than reporting a single point estimate (e.g. "the average screen time is 3 hours per day"), a confidence interval provides an interval, such as from 2 hours to 4 hours.

A confidence interval is based on a pre-defined coverage probability, called confidence level, typically 95%. A 95% confidence level does not imply a 95% probability that the true parameter lies within a particular CI calculated from a sample (such interpretation would be associated with the credible interval in Bayesian inference). The confidence level instead reflects the long-run performance of the method used to generate the interval. In other words, if the same sampling procedure were repeated 100 times from the same population, approximately 95 of the resulting intervals would be expected to contain the true population mean. The frequentist approach sees the true population mean as a fixed unknown constant, while the confidence interval is calculated using data from a random sample. Because the sample is random, the interval endpoints are random variables.

## Definition

Let be a random sample from a probability distribution with statistical parameter . Here, is the quantity to be estimated, while includes other parameters (if any) that determine the distribution. A confidence interval for the parameter , with confidence level or coefficient , is an interval determined by random variables and with the property:

The number , which is typically large (e.g. 0.95), is sometimes given in the form (or as a percentage ), where is a small positive number, often 0.05. It means that the interval has a probability of covering the value of in repeated sampling.

Alternatively, some authors simply require that

The confidence level can be described as "at least ". When it is known that the coverage probability can be strictly larger than for some parameter values, the confidence interval is called conservative, i.e., it errs on the safe side.

In many applications, confidence intervals that have exactly the required confidence level are hard to construct, but approximate intervals can be computed. The rule for constructing the interval may be accepted if

to an acceptable level of approximation.

### Methods of derivation

There are many ways of calculating confidence intervals, and the best method depends on the situation. Two widely applicable methods are bootstrapping and the central limit theorem. The latter method works only if the sample is large, since it entails calculating the sample mean and sample standard deviation and using the asymptotically standard normal quantity

where and are the population mean and the sample size, respectively.

## Example

Suppose is an independent sample from a normally distributed population with unknown parameters mean and variance Define the sample mean and unbiased sample variance as

Then the value

has a Student's t distribution with degrees of freedom. This value is useful because its distribution does not depend on the values of the unobservable parameters and ; i.e., it is a pivotal quantity.

Suppose we wanted to calculate a 95% confidence interval for First, let be the 97.5th percentile of the distribution of . Then there is a 2.5% chance that will be less than and a 2.5% chance that it will be larger than (as the t distribution is symmetric about 0). In other words,

Consequently, by replacing with and re-arranging terms,

where is the probability measure for the sample .

It means that there is 95% probability with which this condition occurs in repeated sampling. After observing a sample, we find values for and for from which we compute the below interval, and we say it is a 95% confidence interval for the mean.

## Interpretation

Various interpretations of a confidence interval can be given (taking the 95% confidence interval as an example in the following).
- The confidence interval can be expressed in terms of a long-run frequency in repeated samples (or in resampling): "Were this procedure to be repeated on numerous samples, the proportion of calculated 95% confidence intervals that encompassed the true value of the population parameter would tend toward 95%."
- The confidence interval can be expressed in terms of probability with respect to a single theoretical (yet to be realized) sample: "There is a 95% probability that the 95% confidence interval calculated from a given future sample will cover the true value of the population parameter." This essentially reframes the "repeated samples" interpretation as a probability rather than a frequency.
- The confidence interval can be expressed in terms of statistical significance, e.g.: "The 95% confidence interval represents values that are not statistically significantly different from the point estimate at the .05 level."

### Common misunderstandings

Confidence intervals and levels are frequently misunderstood, and published studies have shown that even professional scientists often misinterpret them.

Contrary to common misconceptions, a 95% confidence level does not mean that:
- for a given realized interval there is a 95% probability that the population parameter lies within the interval;
- 95% of the sample data lie within the confidence interval; or
- there is a 95% probability of the parameter estimate from a repeat of the experiment falling within the confidence interval computed from a given experiment.

For example, suppose a factory produces metal rods, and a random sample of 25 rods gives a 95% confidence interval of 36.8 to 39.0 mm for the population mean length.
- It is incorrect to say that there is a 95% probability that the true population mean lies within this interval: the true mean is fixed, not random. The true mean could be 37 mm, which is within the confidence interval, or 40 mm, which is not; in any case, whether it falls between 36.8 and 39.0 mm is a matter of fact, not probability.
- It is not necessarily true that the lengths of 95% of the sampled rods lie within this interval. In this case, it cannot be true: 95% of 25 is not an integer.
- It is not generally true that there is a 95% probability that the sample mean length (an estimate of the population mean length) in a second sample would fall within this interval. In fact, if the true mean length is far from this specific confidence interval, it could be very unlikely that the next sample mean falls within the interval.
Instead, the 95% confidence level means that if we took 100 such samples, we would expect the true population mean to lie within approximately 95 of the calculated intervals.

Interpreting confidence intervals is especially tricky when multiple groups are involved. Two common misconceptions are: that two groups are significantly different if their CIs "just touch," and that they differ when one group's CI excludes the other's mean. Neither of these is true in general, but even experienced researchers often make these mistakes.
