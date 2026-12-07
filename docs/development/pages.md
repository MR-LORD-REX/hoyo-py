# Documentation and GitHub Pages

Install `.[docs]`, then run `python -m mkdocs serve` for a local preview or
`python -m mkdocs build --strict` to produce `site/`. API signatures and model
attributes are generated from the same source used by the SDK.

The documentation is grouped into guides, public API methods, return-model
families and maintainer references. Update the appropriate folder whenever a
method, alias, return type or availability guarantee changes.

To publish in your GitHub repository:

1. Push the source and workflows to your chosen repository.
2. In **Settings ? Pages ? Build and deployment**, choose **GitHub Actions**.
3. Keep the default branch `main`, or edit `.github/workflows/pages.yml` to match.
4. Push to that branch or run the Documentation workflow manually.

The build job installs the SDK/docs dependencies, runs a strict build and uploads
the native Pages artifact. Only the deployment job has Pages write permissions.
The `github-pages` environment records the actual deployment URL. No repository
URL or published site is assumed in this checkout; add `site_url` to
`mkdocs.yml` when you know your final domain. Relative navigation works for a
project Pages site without baking in a guessed organization name.
