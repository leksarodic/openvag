# GitHub Pages Site

The project site is a dependency-free static page at `docs/index.html`, styled by
`docs/assets/site.css`. It uses the generated hardware renders, UI screenshots, schematic preview
and links to the GitHub-hosted documentation.

## Deployment

`.github/workflows/pages.yml` publishes the `docs/` directory with the GitHub Pages Actions
artifact/deploy flow. The job is skipped on private repositories; GitHub Pages on a private
repository requires a paid plan.

To publish:

1. Make the repository public, or use a plan that supports private Pages.
2. Repository **Settings → Pages → Build and deployment → Source: GitHub Actions**.
3. Run the **Pages** workflow (or push a change under `docs/`).
4. Set the repository homepage to the Pages URL shown by the workflow.

The intended project URL is `https://leksarodic.github.io/openvag/`. The repository homepage is
currently set to the README because Pages cannot be enabled for this private repository on the
current plan.

## Local check

```bash
python tools/check_site.py
# or
cd docs && python3 -m http.server 8099
```
