# Knowledge base paths and machine entry points

Readers navigate the site through its sections. Crawlers and agents use separate files for site navigation, entity relationships and service discovery.

| Machine files in the planned layout | Purpose |
| --- | --- |
| `/_ontology/schema.yaml` | Defines entity types, predicates and constraints. |
| `/_ontology/index.json` | A compact directory for deduplication and alignment across agent sessions. |
| `/_ontology/graph.jsonld` | The complete entity relationship graph. |
| `/llms.txt` | Static document navigation and MCP connection instructions. |
| `/sitemap.xml` | Lists canonical URLs of published pages. |
| `/.well-known/mcp.json` | The MCP service discovery manifest. |

The build currently publishes a sitemap. The other paths are reserved for generated data and future MCP services.
