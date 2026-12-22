# 0008. Publish the dbt documentation on GitHub Pages, built from recorded data

Status: accepted (milestone M8)

## Context

dbt generates a documentation site (descriptions, columns, tests and an interactive lineage
graph) that explains the project better than any diagram written by hand. It is only useful if
people can open it without cloning the repository and starting Docker.

`dbt docs generate` needs a database: it asks Postgres for the type of every column, so the
models must already exist.

## Decision

- A workflow (`.github/workflows/docs.yml`) builds the site on every push to `main` and
  publishes it with `actions/deploy-pages`. Pull requests that touch dbt only build it, which
  proves the site can still be generated without publishing anything.
- The site is built the same way as the CI warehouse job: an empty throwaway Postgres, the
  recorded API responses in `tests/fixtures`, `dbt build`, then `dbt docs generate`.
- Only `index.html`, `manifest.json` and `catalog.json` are published.

## Alternatives considered

- **Build the site against the real warehouse**: the project would document real row counts,
  but CI has no access to it, and the data is public but large and not versioned. The
  documentation describes the structure, which is identical.
- **Commit the generated site to a `gh-pages` branch**: the generated files would pollute the
  history and could drift from the code. Deploying an artifact keeps them out of git.
- **Host the site elsewhere (S3, Netlify)**: needs an account and a secret for something GitHub
  already offers for free.

## Consequences

- The documentation is always the one of `main`: nothing to update by hand.
- Pages must be enabled once in the repository settings, with "GitHub Actions" as the source.
- The catalog carries column types, not statistics, so building it from fixtures loses nothing.
