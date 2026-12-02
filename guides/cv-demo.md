# Reproduce the fictional CV

Run this in a fresh checkout before replacing the starter data. The job is
fictional and marked historical. The demo only generates a local preview.

```sh
uv sync --locked
uv run python -m jobsearch init
uv run python -m jobsearch import --file examples/job.json
uv run python -m jobsearch prepare f47e84018156554f --track software \
  --claims current-role,previous-api,previous-ui,research-eval,project-tests \
  --editorial examples/cv-editorial.json --preview
```

Open `cv.pdf` in the package directory printed by the last command. The default PDF fits one A4 page. Inspect the rendered page and compare extracted text with the selected claims. The package includes the LaTeX source and records the PDF hash before it is selected for upload.

## Give this prompt to your agent

> Read AGENTS.md, the create-cv skill, and this guide. Reproduce the catalog CV
> with the supplied fictional data. Read the full job description and map each
> requirement to a claim and its source. Open the generated PDF, inspect its layout, and check the extracted text against the profile and selected claims.
> Then use this workflow with my own verified profile, evidence and target job.
> Keep my exact roles and dates, ask about unknown facts, and prepare a preview
> for review. Do not submit applications or send messages.

## Follow the evidence

| Job requirement | Selected claim | What it proves |
|---|---|---|
| Build Python APIs | `previous-api` | Alex built a catalog lookup and filtering service using Python and FastAPI. |
| Build React and TypeScript interfaces | `previous-ui` | Alex built the catalog interface and handled keyboard use, empty results and errors. |
| Evaluate retrieval quality | `research-eval` | Alex compared retrieval methods in a research role. |
| Maintain automated tests | `project-tests` | Alex added integration tests in a personal project. |

The brief also selects `current-role` to give the current job one factual line.
The sample does not establish how Alex collaborated on delivery, so the CV
makes no collaboration claim.

The [master CV](../examples/career/master-cv.md) gives the full chronology.
The [profile](../examples/career/profile.json) supplies roles, dates, education
and contact fields. The [claim bank](../examples/career/claims.json) ties each
bullet to an exact quote in the [source notes](../examples/docs/evidence.md).
The [editorial brief](../examples/cv-editorial.json) controls the summary,
sections, skills and section order. The CLI binds it to this job's ID and listing
hash. For a different job, use the values from `show JOB_ID` and choose claims
that support the new brief. Keep your personal inputs in the ignored workspace
directories.

## Editable LaTeX layout

[The standalone LaTeX template](../examples/templates/catalog-cv.tex) uses
the same tailored sample content in a Latin Modern layout. With TeX Live or
MacTeX installed, compile it from the checkout root.

```sh
mkdir -p out
pdflatex -interaction=nonstopmode -halt-on-error -no-shell-escape \
  -output-directory=out examples/templates/catalog-cv.tex
```

Open `out/catalog-cv.pdf` to see the standalone fictional example. For a tailored application, use the versioned PDF from `prepare`, which uses the same template preamble.
