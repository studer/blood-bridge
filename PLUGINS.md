# Write a Blood Bridge plugin

Choose a public HTML page with server-rendered results, a JSON index or a structured Markdown catalogue. A plugin describes the page in one UTF-8 JSON file. The core owns the network calls, browser flags, result IDs, output limits and tool descriptions.

Bridge assigns each plugin its own in-memory browser context. Plugin files cannot choose a profile, supply credentials, run scripts or access another plugin’s cookies. Keep session data out of JSON and fixtures.

The format below covers public sites. The dedicated [Runbox 6 plugin](authenticated/runbox.json) also defines `signed_in` and `mailbox` selectors for the viewer. The Runbox command pins its host and accepts only a numeric `message` parameter on `/mail/read`. Copying those selectors into a public plugin will fail validation.

## Blood examples

- Duplicate [Awesome Blood](plugins/awesomeblood.json) for a JSON array of projects with individual HTML detail pages. Search stays local.
- Duplicate [BloodBuilds](plugins/bloodbuilds.json) for a website search form. Its query goes to the website. The link selector targets the project page and the allowed prefix excludes submission and creator links.
- Duplicate [Bloodbath](plugins/bloodbath.json) for a downloadable index. Select **Markdown catalogue** when starting from scratch. The index is fetched through Blood Browser. Matching and detail reads happen locally.

## Create a personal plugin

1. Choose **Manage plugins → Create plugin**. To start from an existing definition, use **Duplicate** on its card. Give it a unique lowercase ID and enter just the HTTPS hostname, such as `books.toscrape.com`. Personal plugins reserve the IDs `runbox` and `mail` for the dedicated mail servers.
2. For Markdown, enter the file path and the three markers below, then go to review. For HTML or JSON, enter the search page or index path. Leave the query parameter blank to filter the fetched page locally. For a website search, supply its GET parameter and exact no-results text. Supply the CSS selectors or the JSON fields described below.
3. For HTML or JSON, choose the narrowest detail path prefix and the heading and body selectors. Select **Review plugin**. Review checks the definition locally. Check real page matches by running a search and opening a result after installation.
4. Choose **Approve and install**. Bridge writes the public format below to `~/.blood-bridge/plugins/<id>.json`. You can also use **Copy JSON** in the review screen. The local settings in `~/.blood-bridge/library.json` contain only disabled IDs and approved ID/host pairs.

Use **Import JSON** to install a shared file by absolute path, `~/` path or clipboard. Review the host and paths before approving. To revise a personal file, edit its JSON and reopen Bridge. Changing the host requires reviewing the file again. Removing a plugin keeps its file. You can import that same file again. Personal plugins need no build step.

## Add a project plugin

1. Copy a Blood example above or [books.json](plugins/books.json) for local HTML filtering. Save it as `plugins/<id>.json`, then set the matching ID and host.
2. For Markdown, check the section heading, entry marker and summary prefix. For HTML, find the repeated result element. Choose selectors for its title, summary and link. Set the narrowest detail directory that covers the links you intend to follow. Pick selectors for the linked page's heading and body.
3. Review the host and paths. To enable the site locally, add a line such as `library catalog.example.org` to `sites.txt`, with a single space between ID and host. Site approval stays separate from community plugin files.
4. Run `./bridge check`. For Markdown, use one synthetic `fixtures/<id>/search.md` file. For HTML, put small synthetic pages in `fixtures/<id>/search.html` and `fixtures/<id>/detail.html`. Run `./bridge example <id> "sample query"`. The detail fixture stands in for any matching link. The remote-search fixture returns the same page for every query.
5. Run `./bridge preview <id> "public query"` to check live markup. Restart the MCP server to expose the new tools. Share the JSON and synthetic examples without any account data.

## Format 1

The loader rejects unknown fields, unsupported versions and files over 8,192 bytes. Use unique JSON keys. `check` validates project plugins independently of personal settings. During server startup invalid definitions are skipped with a warning. A malformed personal settings file stops startup to avoid accidentally restoring access.

The desktop reads optional display fields from the same JSON. Use ASCII letters, numbers, spaces and the punctuation in `_ .+&'-`. Choose examples that work within the page's actual coverage. Restart `./bridge ui` to reload the project files or run `make app` to refresh the macOS bundle.

| Key | Meaning |
| --- | --- |
| `version` | Integer `1`. |
| `id` | Lowercase ASCII letter followed by up to 31 lowercase letters, digits or underscores. Must match the filename stem. |
| `name` | Optional sidebar label, up to 30 characters. Defaults to the ID. |
| `coverage` | Optional description of the searchable content, up to 42 characters. Defaults to “First page” or “Website search” based on the search mode. |
| `examples` | Optional array of up to three distinct nonblank queries of up to 16 characters each. Clicking an example runs the same search as pressing Enter. |
| `host` | Lowercase public DNS name only. HTTPS is fixed. |
| `max_html_bytes` | Optional response limit in bytes, from 1 to 1,000,000. JSON indexes allow up to 2,500,000 for search only. The default is 100,000. The same limit applies to fixtures. |
| `search.path` | Absolute path on that host, such as `/search/`. |
| `search.parameter` | Form query key such as `q`. The core percent-encodes the query. An empty string selects local substring filtering over title and summary, with ASCII case folding. |
| `search.rows` | CSS selector for repeated rows or `[]` for a JSON array. For remote search, include the site's empty-result row too. |
| `search.title`, `search.link`, `search.summary` | CSS selectors relative to each row. If the row itself matches `search.link`, Bridge reads its `href`. Otherwise it reads the first matching descendant. A missing summary yields an empty string. |
| `search.empty_text` | Exact trimmed text of a single empty row, such as `No results found.`. Required for remote search. Use an empty string for local filtering. |
| `detail.prefix` | Allowed path directory, starting and ending with `/`. Prefer a specific directory like `/catalogue/`. |
| `detail.trailing_slash` | Set to `true` when links omit a slash required by the canonical detail URL. |
| `detail.title`, `detail.body` | Page-level CSS selectors. Both must return nonempty text. |

## JSON indexes

Choose **HTML or JSON** and enter `[]` as the result row for a top-level array of objects. Leave both `parameter` and `empty_text` empty. Use string field names for `title` and `link`. The `summary` can name several space-separated fields. For example, `repo description` includes the owner, repository and description in the searchable text. Field names accept ASCII letters, digits, hyphens and underscores.

Bridge reads the index with Blood Browser and filters it in Blood. Links must be root-relative or absolute HTTPS URLs within the configured host and detail prefix. Other entries count as skipped. An empty array returns no matches. A nonempty array with no usable entries signals a layout error. Use `search.json` for the search fixture and `detail.html` for the detail fixture. HTML selectors still apply to detail pages. A selected definition list (`dl`) formats its terms and values on separate lines.

## Markdown catalogues

Use a single `markdown` object in place of the HTML `search` and `detail` objects. Common fields, including `max_html_bytes`, apply to both formats. The Markdown reader supports a simple line-based directory layout.

| Field | Bloodbath example | Meaning |
| --- | --- | --- |
| `markdown.path` | `/llms-full.txt` | Absolute path on the approved host. |
| `markdown.section` | `## All entries` | Exact level-two section heading. Stop at the next level-one or level-two heading. |
| `markdown.heading` | `####` | Three to six hashes. The text after the following space becomes the title. A new heading ends the current entry. |
| `markdown.summary` | `- Description:` | Literal line prefix for the summary. Entries without a summary are skipped. |

The query matches titles and entry bodies with ASCII case folding. Each match has its own ID even when two titles are identical. The source URL points to the catalogue. A read returns the stored entry text, including any links, without further requests. Missing sections and unrecognised layouts produce an error. A valid catalogue with no matches returns an empty list.

## Make selectors resilient

Prefer semantic elements and stable classes. Comma-separated CSS selectors can cover alternative layouts. The first matching element in document order wins for scalar fields. Selectors are limited to 180 ASCII characters and a subset of CSS punctuation described in the schema. The loader checks the character set. Test actual CSS matches with fixtures and a live preview.

Search queries must contain non-whitespace text and fit within 200 bytes. Detail links must resolve to the same HTTPS host under the configured prefix. Paths accept ASCII letters, digits, slash, underscore, hyphen, tilde and dot, up to 1,024 bytes. Double slashes, dot-prefixed segments, percent escapes, query strings and fragments are excluded from detail URLs.

A missing row selector or a page with no usable rows reports a layout error unless the configured empty message matches. A valid catalogue with no local matches returns an empty list. For partially broken pages, check `skipped`. Output limits are 240 bytes per title, 500 per summary and 5,000 per detail body. Truncation preserves UTF-8 character boundaries.

Before sharing, test a match, an empty result, a broken selector, an off-site link and a changed detail layout. The [integration tests](tests/test_bridge.py) show how to exercise these cases without contacting a website.
