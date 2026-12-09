BUDT 704 Final: Lean Study Guide
Only the topics from the review class. 25 questions in 40 minutes, conceptual, MCQ plus 1–2 line short
answers. No Agentic AI.

 1. Issues with AI (know the list)
Adversarial attack · Fake stuff (deepfakes, fake news) · Algorithmic bias · Interpretability · Algorithmic
collusion · Violation of privacy · Environmental issues · Copyright issues
   Adversarial attack: slightly altered input tricks the model into a wrong prediction. Fix: more testing,
   better interpretability.
   Algorithmic bias: e.g., Google Translate assigning "he"/"she" by stereotype. Fix: balance the training
   data.
   Privacy fix: differential privacy.
   Why AI has these issues: we moved from rules written by experts to rules learned from data (black
   boxes).

 2. Causality
 X causes Y requires: (1) X is correlated with Y, (2) X comes before Y in time, (3) the link is not due to
 an omitted variable.
   Confounding variable: a third factor drives both (ice cream and sunburn are both caused by hot
   weather).
   Why randomize? It removes bias: confounders get spread evenly across the groups.

 3. Models
                Parametric                                 Non-parametric
 Examples       Linear and logistic regression             KNN, decision trees
 Key idea       Learns parameters from training data       No parameters (may have hyperparameters)
 Assumptions    Many (con)                                 None or very few
 Good for       Interpretation (pro)                       Complex data (but slow)
           Parameters                         Hyperparameters
 What      Learned by the model (β            Chosen before training (p-value cutoff, number of variables, k
           coefficients)                      in KNN)
 Tuned     Training data                      Validation data
 on

 4. Linear Regression
Models a continuous Y using X variables. R² = % of Y explained. p < 0.05 = significant.
Issue                  What it is                                                Fix
Multicollinearity      X variables correlated with each other → underconfident   VIF > 4, drop the variable
Heteroskedasticity     Variance of Y changes with X → overconfident              Robust standard errors
Non-normal errors      p-values are wrong (either way)                           Box-Cox transform
Endogeneity (severe)   An omitted variable                                       Fixed effects, DID, PSM
  Fixed effects: controls for everything that's constant over time.
  DID: (treated after − before) − (control after − before).
  PSM: match each treated unit with a similar control unit.

5. Variable Selection
  Exhaustive / best subset: try every combination. Very slow.
  Forward: start with none and add one at a time.
  Backward: start with all and remove one at a time. Needs N > P.
  Hybrid: add and also remove at each step.
  Models are judged with AIC/BIC (lower is better) or adjusted R² (higher is better).
 R² vs adjusted R²: R² keeps going up with every variable you add, even useless ones. Adjusted R²
 penalizes extra variables.

6. Classification Metrics
Metric                    Formula             Question it answers
Recall = Sensitivity      TP / (TP + FN)      Of the actual positives, how many did we catch?
Specificity               TN / (TN + FP)      Of the actual negatives, how many were correct?
Precision                 TP / (TP + FP)      Of the predicted positives, how many are real?
 Bank (fraud) → care about recall (don't miss fraud). Cop (arrests) → care about precision (don't
 arrest innocent people).

7. ROC, Gain and Lift
  ROC curve: true positive rate vs false positive rate. Each point is one cutoff.
  Best curve: the one closest to the top-left. The diagonal is random (worthless).
  Best cutoff: the elbow of the curve. To maximize recall, lower the cutoff.
  When to make one: when choosing a cutoff for a classifier, or comparing classifiers.
  Gain/lift: how much better the model is than random. Lift of 7.4 in the top decile = 7.4× more
  positives than random.
  Good lift chart: the bar heights fall sharply. The model packs the positives into the first deciles.
  Equal bars = no better than random.
  Validation: train/validation/test split, k-fold, LOOCV (k = n).

8. Decision Trees
 Why use them? Easy to interpret, and cost effective: you don't need all the variables to make a
 decision.
  Pruning reduces overfitting. Trees are unstable: a small change in the data can change the whole
  tree.
9. Ensembles
           Bagging                        Boosting
How        Parallel, random samples       Sequential, each model fixes the previous one's errors
Reduces    Variance (can underfit)        Bias (can overfit)
 Random forest: many trees, majority vote.
 Why trees? They're unstable, which gives the ensemble diversity.
 Pro: parallel processing. Con: lose interpretability.

10. Interpretability
             Global                                           Local
Question     How does the model behave overall?               Why this one prediction?
Example      "Income up → loan acceptance up"                 "Why did my loan get rejected?"
Tools        Variable importance, PDP                         SHAP (and LIME)
 Need local because: the explanation can differ for each data point.
 Variable importance: how much a variable matters (no direction). PDP: shows the direction as X
 changes.
 SHAP: base value + each variable's push = this prediction. Red pushes up, blue pushes down.

11. Recommender Systems
 Association rules (market basket): items bought together. Lift is the best metric: > 1 = real link, 1 =
 independent.
 Collaborative filtering: predicts missing ratings from similar users or items.
 Cold start: a new item with no ratings, so neither user-based nor item-based CF works.
 Quick Skim: Not Reviewed in Class, but In Scope (10 min)
Low odds of showing up. If it does, it will be an easy MCQ.
   Data visualization (Tufte):
      Scale properly. Lie factor = how much the graphic exaggerates the real change. Class example:
      barrel volume grew 4280% for a real 454% price rise, a lie factor of 9.4.
      Label clearly.
      Don't omit the baseline.
      Bar charts beat pie charts because sizes are easier to compare.
      Avoid chart junk.
   Data types:
      Continuous: e.g., length.
      Nominal: categories with no order, e.g., gender, marital status.
      Ordinal: categories with an order, e.g., grade.
      Binary: yes/no.
      Rows = records = observations. Columns = fields = features = variables.
   Logistic regression: estimates the probability of a class, then a cutoff turns it into yes/no. The
   cutoff sets sensitivity and specificity, and the ROC curve shows that trade-off. A logit of 0 = even
   odds (p = 0.5).
   Prediction vs explanation:
      Prediction = "what next?" Assumption violations are OK; only accuracy matters.
      Explanation = "why / how?" Test hypotheses, so coefficients and p-values matter.
   Control vs interaction:
      Control variable: rules out alternative explanations.
      Interaction term (X1×X2): lets X1's effect depend on X2.
   Model tuning: grid search tries many hyperparameter values and keeps the best on validation data.
   With very imbalanced data (the caravan insurance example), the tuned model can end up no better
   than the naive prediction.
   KNN: non-parametric; predicts from the k nearest data points. k is a hyperparameter.
   Text analytics: sentiment polarity runs from −1 (negative) to +1 (positive); subjectivity runs from 0
   (objective) to 1 (subjective). Word clouds show the most frequent words.
   RAG (from a weekly quiz; LLMs were probably taught after recommender systems, so likely out of
   scope): LLMs don't have your private data, and RAG (retrieval-augmented generation) is the
   technique that gives them access to it.
   AI vs ML vs deep learning: nested circles. Deep learning ⊂ machine learning ⊂ AI.
