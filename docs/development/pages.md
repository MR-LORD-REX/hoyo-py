# Documentation and GitHub Pages

Install the contributor dependencies, then run `python -m mkdocs serve` to
preview the site or `python -m mkdocs build --strict` to produce `site/`.
API signatures and model attributes are generated from the SDK source.

## Documentation layout

- `guides/`: common setup, credentials, languages and error/lifecycle behavior.
- `reference/`: shared configuration and response types.
- `games/<game>/`: each game's overview, regions, assets, public methods and
  return models. Game API pages live in `api/`, with return types in `models/`.
- `development/`: contributor workflows and upstream maintenance.

A new game receives one navigation group and its own directory; shared guides
and existing game URLs stay stable. Follow [Adding a game](architecture.md#adding-a-game)
when expanding the site. Keep links relative between source pages so the site
works both in a preview and beneath the project's Pages URL.

## Navigation and appearance

The desktop layout keeps a sectioned navigation sidebar on the left and the
current page's table of contents on the right. Navigation groups open by default
so public methods and return-model pages are visible without extra clicks.
The table of contents follows the active heading, and long pages offer a
back-to-top button.

New visitors start in dark mode. The sun/moon toggle in the header switches
between light and dark, and the selected theme is remembered in that browser.
Game-specific documentation stays grouped under its game as the library grows.

## Publish

The repository is [MR-LORD-REX/hoyo-py](https://github.com/MR-LORD-REX/hoyo-py).
The configured Pages address is `https://mr-lord-rex.github.io/hoyo-py/`;
publication is performed by the Documentation workflow.

1. Push the source and workflows to the repository's `main` branch.
2. Under **Settings > Pages > Build and deployment**, choose **GitHub Actions**.
3. Push another documentation update or run the Documentation workflow manually.

The build job performs a strict MkDocs build and uploads the Pages artifact.
Only the deployment job has Pages write permissions. The `github-pages`
environment records the actual deployment URL. `site_url`, repository links and
edit links are already configured in `mkdocs.yml`.
