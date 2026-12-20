# universal-engineering-optimization-studio v0.1.0

Experimental preview for local use. Run constrained and multi-objective optimization studies with evaluation budgets, checkpoints and Pareto analysis.

## Try the release

Use Python 3.14 in an activated virtual environment. Start at the root of a fresh source checkout. The commands below target the core example. See the README for additional interfaces and platform requirements.

~~~shell
python -m pip install -e ".[dev]"
ueos example sphere --output sphere.json
ueos problems validate sphere.json
~~~

## Verification

99 Python and nine UI tests passed. The packaged UI served a three-evaluation study and exported it. These results come from local Windows verification. They exclude hosted CI for this release. No physical validation or security certification is claimed.

## Operating limits and security

Use trusted evaluators. Seeded studies support reproducibility within the documented environment. No global optimum is guaranteed. Follow the private reporting guidance in SECURITY.md. Remove credentials, local paths and proprietary inputs from reproductions.

## Further work

Compare more termination criteria and independent benchmark problems.
