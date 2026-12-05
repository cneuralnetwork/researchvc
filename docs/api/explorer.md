---
hide:
  - toc
---

# API explorer

Interactive reference generated from the server's OpenAPI schema
([download `openapi.json`](openapi.json)). A running server also serves its live schema at
`/api/v1/openapi.json` and interactive docs at `/api/v1/docs`.

<div id="swagger-ui"></div>
<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/swagger-ui-dist@5/swagger-ui.css">
<script src="https://cdn.jsdelivr.net/npm/swagger-ui-dist@5/swagger-ui-bundle.js"></script>
<script>
  window.addEventListener("load", function () {
    SwaggerUIBundle({ url: "../openapi.json", dom_id: "#swagger-ui", deepLinking: true,
      docExpansion: "none", defaultModelsExpandDepth: -1, supportedSubmitMethods: [] });
  });
</script>
