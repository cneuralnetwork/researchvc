# Documentation website

MkDocs site (custom theme in `theme/`, following the ResearchVC docs design) built from the Markdown in `/docs` (single source of truth).

```bash
make docs-serve     # http://localhost:8001 with live reload
make docs           # strict build (fails on broken links) → var/docs-site/
make docs-gen       # regenerate CLI reference + OpenAPI pages from the code
```

The output in `var/docs-site/` is plain static HTML; host it on any static host
(GitHub Pages, Netlify, S3, nginx). Set `site_url` in `mkdocs.yml` to the public URL.


