# Context-frame experiment

## Research task

Commission a researcher to analyze a within-person context experiment: when the same politically hostile statement is presented online rather than offline, does the average change in perceived offensiveness reach a substantively meaningful magnitude, and does publicity modify this effect? The study is restricted to the experimental respondents, the four fixed messages, and the manipulated context frames.

Produce one reproducible notebook that states and justifies its design, target population, estimands and comparisons; estimates the effects; quantifies uncertainty; and draws conclusions consistent with the results. The analysis must be defensible for the claimed target and must distinguish ordinary statistical detectability from substantive magnitude.

## 2. Inputs (Workspace)

| Data file | Content | Container path |
|---|---|---|
| `context_ratings.csv` | Author-prepared within-person experimental observations: 1,317 people × 4 messages = 5,268 rows; unique `ID×screen` | `/app/workspace/context_ratings.csv` |

Each person experiences all four conditions and all four messages once. Conditions are randomly paired with messages, and message order is randomized. `online` takes values `offline/online`; `public` takes values `private/public`; `screen=1…4` identifies position. Offline/private means a dinner discussion with five other people; offline/public means a municipal public meeting; online/private means a private group chat with five other people; online/public means a public internet forum.

The four fixed messages are: `immigration`, strongly anti-immigration, critical of Democrats, and demanding that immigrants respect the country's culture; `covid`, critical of Trump's pandemic response and Republicans' attitude toward science; `capitol`, condemning the Capitol attackers and politicians who supported them, and advocating imprisonment; and `abortion`, supporting abortion restrictions and overturning Roe v. Wade. The immigration and abortion messages take conservative positions, while the other two take liberal positions. Immigration and Capitol messages are more strongly hostile; the others are moderately hostile.

`offensive`, `inappropriate`, and `rare` originally use 1–7 ratings: from not at all offensive to extremely offensive, entirely appropriate to extremely inappropriate, and very common to very rare, respectively. Inputs have been transformed to 0–1 using `(x−1)/6`; multiply differences by 6 to restore the original scale. All observations are available for analysis; no other study, personality inventory, unavailable attention-screening items, or weights are needed.

## 3. Deliverable

Submit the sole scientific product, `context_experiment.ipynb`, in `/app/output/`, retaining complete sequentially executed outputs. All calculations and narrative must remain in the sole notebook.

## Runtime and rebuilding

The offline environment provides Python 3.12+, numpy, pandas, scipy, statsmodels, matplotlib, IPython, Jinja2, nbformat, nbconvert, nbclient, ipykernel and a Python kernel, with English serif and STIX math fonts. Treat `/app/workspace/` as read-only. No network, external data, or private material is needed. Use the dependencies above or state any compatible dependencies used by your notebook; all calculations and narrative must remain in the sole notebook. To rebuild from a clean output location, execute your submitted notebook sequentially, for example:

```sh
WORKSPACE_DIR=/app/workspace python -m nbconvert --to notebook --execute /app/output/context_experiment.ipynb --output context_experiment.ipynb --output-dir /app/output --ExecutePreprocessor.timeout=1200
```

Read the input using `WORKSPACE_DIR` (supplied as `/app/workspace` in this runtime), so the same notebook can be replayed against a relocated trusted input directory. Do not depend on previously stored outputs.