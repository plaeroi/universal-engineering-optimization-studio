"""Mean-plus-SD optimization with common environmental samples and empirical chance feasibility."""

from ueos.sdk import Algorithm, Engine, Robust, Uncertainty, template

p = template("beam")
p.algorithm = Algorithm(name="nsga2", population=12)
p.budget = 384
p.robust = Robust(
    parameters=[Uncertainty(id="load", distribution="uniform", low=900, high=1100)],
    samples=8,
    seed=17,
    formulation="mean_std",
    risk=1,
    probability=0.95,
)
e = Engine(".ueos/robust-example.sqlite")
try:
    s = e.create(p)
    e.run(s["id"])
    print(e.export(s["id"]))
finally:
    e.close()
