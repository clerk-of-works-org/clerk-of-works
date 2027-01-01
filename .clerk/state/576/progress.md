# 576: One failing check in the pipeline does not hide what the others would say

- 2027-01-01 21:01 UTC: Every check in the three generated pipelines runs after a failure, and the job still fails. The page says what to change by hand, also for 0.10.0 and older. Next: review. Open: the first real run on GitHub must show that a step with !cancelled() runs after a failure and the job stays red.
