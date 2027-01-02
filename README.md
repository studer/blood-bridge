<div align="center">

<img src="docs/bridge.svg" alt="Blood Bridge" width="100%">

[![Written in Blood](https://awesome-blood.com/badges/written-in-blood-dark.svg)](https://github.com/awesome-blood/awesome-blood)

**Give an AI assistant two tools for each site you choose. Search the site and read a result.**

[Quick start](#quick-start) · [Connect an MCP client](#connect-an-mcp-client) · [Desktop](#desktop) · [Write a plugin](PLUGINS.md) · [Scope and trust](#scope-and-trust) · [MIT licence](#licence)

</div>

Blood Bridge is a local Model Context Protocol (MCP) server and desktop app built with [Blood](https://github.com/anomalyco/blood) and [Blood Browser](https://github.com/context-dot-dev/blood-browser). A small [JSON plugin](plugins/bloodbuilds.json) defines each site’s search and detail pages. Add a site in the app, review the host and paths, then share the file with someone else. No rebuild required.

> *Find Hemoglobin on Awesome Blood. Which licence does G-man3207’s project use?*

Bridge searches the directory, returns matching projects and lets the assistant read one by ID. The plugin limits where the browser can go. Each client and site gets its own in-memory session.

> [!NOTE]
> **0.7 · Experimental.** Start with the seven public plugins below. The [local mail demo](#try-authenticated-mail) uses fictional messages. [Runbox 6](#runbox-6) is a separate experiment. End-to-end live mailbox access is unverified.

## Quick start

Use Blood 0.0.30, Make and Python 3.11+ on Apple Silicon macOS or Linux (arm64 or x86-64). For arm64 builds, use Apple Clang 17+ on macOS or upstream Clang 18+. Linux x86-64 needs Clang 16+.

The browser target downloads the [Blood Browser 0.1.14 release](https://github.com/context-dot-dev/blood-browser/releases/tag/v0.1.14) and verifies its SHA-256 before unpacking. The UI needs a local desktop and the Blood UI runtime dependencies, including wgpu-native on Linux.

```sh
git clone https://github.com/studer/blood-bridge.git
cd blood-bridge
make browser build
./bridge check
./bridge example awesomeblood editor
```

The example reads bundled fixtures and should find **Lantern** by Studio. Once installed, it needs no network connection. For a live search, run `./bridge preview awesomeblood Hemoglobin`. Both commands print the search results and then the first match’s details when available.

Run `./bridge ui` to explore the sites yourself, or [connect an MCP client](#connect-an-mcp-client) to use the same plugins from a chat.

## Included plugins

| Plugin | Search | Detail |
| --- | --- | --- |
| [Awesome Blood](plugins/awesomeblood.json) | `awesomeblood_search` filters the [Written in Blood](https://awesome-blood.com/written-in-blood/) repository index locally by project, owner or description | `awesomeblood_get` reads the directory's repository stats, including stars, forks, Blood files and lines, licence and last push |
| [BloodBuilds](plugins/bloodbuilds.json) | `bloodbuilds_search` sends a query to the [directory](https://bloodbuilds.com/search) | `bloodbuilds_get` reads the project description under `/tools/` |
| [Bloodbath](plugins/bloodbath.json) | `bloodbath_search` downloads the [full catalogue](https://bloodbath.sh/llms-full.txt) and filters it locally | `bloodbath_get` reads the matching entry from memory, including repository and demo links as text |
| [Python.org](plugins/python.json) | `python_search` sends a query to the site's search form | `python_get` reads a supported article, such as a release page |
| [Books to Scrape](plugins/books.json) | `books_search` filters the first catalogue page by displayed title or price | `books_get` reads the book description |
| [Quotes to Scrape](plugins/quotes.json) | `quotes_search` filters the first page by quote or author | `quotes_get` reads the author's biography |
| [Toppreise.ch](plugins/toppreise.json) | `toppreise_search` filters the [Top 100](https://www.toppreise.ch/top-products) by product name or displayed CHF total | `toppreise_get` reads the offer count and starting prices with and without shipping |

**Try the Blood examples.** Select Bloodbath and click **Blood Browser**. Open the result to see its description and repository. All entries share the catalogue URL. Switch to BloodBuilds and click **Editor** for the website's own search results and individual project URLs. Select **Awesome Blood** and try **Hemoglobin** or enter `G-man3207/Hemoglobin` to distinguish projects by owner. All three return up to ten matches. Awesome Blood excludes guides and external links. Its statistics reflect the directory’s last update.

Toppreise filters the popular products listed on a single page in memory. A missing result only means the product was absent from that page. The full catalogue search presented a verification screen in Blood Browser. Bridge does not submit the search term to Toppreise or follow retailer links.

## Desktop

On Apple Silicon macOS, run `make app` and double-click **Blood Bridge.app**. The locally signed app includes Blood Browser, the public plugins and the approved sites list. Rebuild it after changing those files.

To use the project files directly on macOS or Linux, run `make browser build` and `./bridge ui` from this folder. Use `./bridge ui /absolute/path/blood-bridge` from another directory. macOS also has [OpenBridge.command](OpenBridge.command).

1. Choose a plugin. The header shows which pages it covers. The footer tells you whether the query stays local or goes to the website. Local filtering still downloads the public page.
2. Type a query and press Enter, or click an example to run it immediately. One background worker handles public requests in order. You can switch sites while it works. Each plugin keeps its own draft, results and open page in memory.
3. Open a result to read it or **Copy link**. Press Escape or select **Back to results** to return. **Reset session** clears only the selected plugin and closes its browser in this app.

**Sessions** manages local Runbox clients with the same controls as `./bridge panel`. Opening the desktop makes no sign-in requests. Public searches and reads use the same plugin format as the MCP server with separate browser contexts.

## Manage plugins

Open **Manage plugins** in the sidebar. The public plugin list is shared by the desktop and public MCP servers running under your OS account. Mail sessions stay separate.

- **Create plugin** starts a form. **Duplicate** copies a working definition and clears the ID. Choose HTML selectors, JSON index fields or Markdown catalogue headings, then choose **Review plugin**. Review the HTTPS host, paths, query destination and tool names. No website is contacted during review.
- **Approve and install** saves a standalone, editable `~/.blood-bridge/plugins/<id>.json`. **Copy JSON** lets you share the definition from the review screen. Personal plugins survive app rebuilds.
- **Import JSON** accepts the full path to a matching `<id>.json` file or JSON copied to the clipboard. It uses the same validation and approval process as the form. Bridge will never overwrite a different file at the destination.
- **Disable** clears that site's desktop tab and closes its browser context. **Enable** makes the site available again. **Remove** withdraws a personal plugin's approval after confirmation and keeps its JSON for reuse. Built-in plugins can be disabled.

Changes take effect in this window immediately. **Restart any running public MCP servers** to pick up the new tool list. Existing processes retain their previous access until stopped. Other open desktop windows also need to reopen. If all plugins are disabled, the app opens in Manage plugins and the MCP server advertises no tools.

## Connect an MCP client

For clients using an `mcpServers` object, replace the two absolute paths below with your own. The directory argument lets the client start Bridge from any working directory. Use `offline` in place of `serve` for a fixture-only session.

```json
{
  "mcpServers": {
    "blood-bridge": {
      "command": "/absolute/path/blood-bridge/bridge",
      "args": ["serve", "/absolute/path/blood-bridge"]
    }
  }
}
```

Bridge works with the model your MCP client selects. The server runs locally and needs no model API key. The client can send results to its model provider, so review the [data flow](#scope-and-trust) before connecting a private account.

Try asking *Find Blood Browser on Bloodbath, read the matching entry and tell me which repository it lists.*

1. The client calls `bloodbath_search` with `{"query":"Blood Browser"}`. Each hit contains an ID, title, summary and URL. `skipped` counts unusable rows encountered. `limited` indicates that another matching hit exceeded the ten-hit cap.
2. The client passes the returned ID to `bloodbath_get` in an object such as `{"id":"bloodbath-1-0"}`. The result contains a title, plain-text body, URL and body truncation flag. IDs refer only to the latest successful search for that plugin in the current process. Search again after reconnecting.
3. The server provides both MCP structured content and JSON text. It never consumes a client-supplied URL. Diagnostics go to stderr.

## Runbox 6

Start a dedicated process per AI client. For example, add this entry to the client's MCP servers.

```json
{
  "blood-bridge-runbox": {
    "command": "/absolute/path/blood-bridge/bridge",
    "args": ["runbox", "/absolute/path/blood-bridge"],
    "env": {"BLOOD_BRIDGE_CLIENT": "My local client"}
  }
}
```

1. Open **Blood Bridge** with `./bridge panel`. Match the client label and session ID, then choose **Sign in**. The label is set locally and is for identification only.
2. Sign in directly in the local Blood UI viewer and open Webmail → Inbox. The footer explains which step is pending. Cancel if the site requires a browser feature that the viewer cannot handle. Remote login is deferred.
3. Choose **Allow read access**. Closing the viewer before approval cancels sign-in. Approval closes the viewer and keeps the isolated browser context in memory. Bridge has no inactivity timer for Runbox. **Revoke** in the panel drops the context and result IDs. Disconnecting the client also ends the session. Runbox can expire its own session, which Bridge detects on subsequent reads.
4. `runbox_search` filters the first inbox page by subject or sender. `runbox_get` accepts an ID from that client's most recent successful search. Opening a message may mark it read. Results can reach the client's model provider. Revocation cannot recall prior results.

The CLI equivalents are `./bridge sessions`, `./bridge login ID` and `./bridge revoke ID`. Only the viewer can grant access. The local control socket under `~/.blood-bridge` accepts status, open and revoke requests from processes with access as your OS user. Each connection has its own in-memory browser and result IDs. Use a separate process for each client.

The viewer forwards input to Blood Browser over its private pipe. The dedicated [Runbox plugin](authenticated/runbox.json) supplies selectors. The [mailbox code](mailbox.blood) pins the HTTPS origin, checks login state again on approval and restricts message URLs. Reads use a clean tab in the same browser context. Unsupported HTML or navigation fails closed. Test with a trial mailbox before relying on a new layout.

For a one-off local check, run `python3 tests/runbox_live.py`. After your approval it searches for “Runbox”, reads the first match and checks revocation. It prints status only and shuts down its client when finished.

## Try authenticated mail

On macOS with Python 3 and the Swift compiler installed, double-click [OpenMail.command](OpenMail.command) to launch the mailbox in your browser. Alternatively, run `make mail` from this directory and open the loopback URL printed in the terminal. Keep the terminal open for the sign-in code. Stop the app with Control-C.

1. Sign in as `alice@example.test` with `lantern` or `bob@example.test` with `harbour`. These accounts and messages are fictional. The six-digit terminal code simulates a second factor and expires after 90 seconds or three failed attempts.
2. Select **Connect Blood Bridge** in the mailbox. This grants local clients running as your OS user read access to the selected demo inbox. The user interface works without granting access.
3. Configure a separate stdio server using the same paths as above, with `"args": ["demo", "/absolute/path/blood-bridge"]`. Run both processes as the same user with the same home directory. The demo exposes only `mail_search` and `mail_get`.
4. Ask *Search my mail for Lantern and tell me where the design review takes place.* With Alice connected, the answer should be Studio 4. With Bob connected, there should be no matches. To test revocation, select **Revoke access** and retry the previous read.

### How access works

- The local [mail app](demo/mail.py) owns sign-in, consent and [session state](demo/auth.py). Passwords, codes and the UI cookie stay outside Bridge. Each new sign-in replaces the active account. The demo supports one active account per OS user.
- [Bridge](auth.blood) checks a private socket at `~/.blood-bridge/mail.sock` on every read. After consent the app supplies an in-memory token and a loopback port. Blood Browser sends the token in a request header to that exact local origin. The server verifies it again on each request. The app rejects write requests made with the token. Any local process with access to the socket can obtain the same grant.
- [mail.json](demo/mail.json) uses the existing site format. The reserved address `https://mail.example.test` identifies demo links in results. Use the returned ID to read a message. Only the separate demo command can map this address to loopback. Public plugins cannot choose the socket or relax network restrictions.
- A grant ends on revocation, sign-out, account change, server shutdown or the original 30-minute session deadline. The next request drops stale access. Sign in again after expiry. A fresh search clears the browser and result IDs while preserving the user's consent.
- By default nothing is remembered across mail server restarts. The optional checkbox saves the synthetic account and original expiry in a local [macOS Keychain item](demo/keychain.swift) named `local.blood-bridge.synthetic-mail`. A marker file records that resume is enabled. Restarting requires **Resume saved session with a code** and a new terminal code. This rotates the grant without extending the deadline. Revoking or signing out clears the saved session. Expired entries are checked on access or startup.
- This demo uses HTTP on loopback and synthetic data. It does not support signing in to third-party providers. Never enter a real password.

## Public website sessions

Each MCP server process owns its own [Session Manager](sessions.blood). The first live search for a plugin starts a dedicated Blood Browser process and creates a private [browser context](context.blood). Bridge controls it over a pipe with no listening port. Subsequent requests for that plugin reuse its cookies and local storage. Two plugins using the same hostname still have separate contexts. Cookies, browser handles and storage are never exposed as MCP arguments or tools.

- To start a clean session for one site, call its search tool with `{"query":"Einstein","fresh":true}`. A valid fresh search closes the old context and invalidates its result IDs before the request. The other sites keep their sessions.
- Bridge checks for 30 minutes of inactivity on each tool call. An idle server can retain processes until the next call or shutdown. A failed browser evaluation drops the affected context. Search again to reconnect.
- Closing the MCP client connection ends the server and its browsers. Bridge creates no persistent profiles or cookie jars. A CLI preview closes its context after displaying the first result. Fixture mode skips the session browser entirely.

## Add a site

Follow the [plugin guide](PLUGINS.md). The [JSON Schema](plugin.schema.json) is associated with `plugins/*.json` in VS Code. The Blood loader checks built-in plugins against [sites.txt](sites.txt) and personal plugins against the local approvals in `~/.blood-bridge/library.json`. Keep that file private. Share only the individual plugin JSON.

## Test

`make test` builds the server, runs Blood checks, lint and unit tests, checks installed plugins and runs the offline integration suite with Python 3 and the real browser. Initial setup may download missing dependencies. The tests add another site to a temporary directory using the same compiled binary.

Run `make test-mail` to exercise the demo with temporary home directories, simulated time and an in-memory substitute for Keychain. The suite uses the actual HTTP server, MCP binary and Blood Browser. It requires loopback access and Python 3.11 or later.

Run `python3 tests/test_fetch.py` to test the browser request policy with a temporary local HTTP server. It needs loopback access and makes no external requests.

For an independent client check, run `python3 tests/client_smoke.py` in an environment with Python package `mcp==2.1.1`. Add `--live` to send public queries and retrieve one detail per site. Live results depend on website availability and markup.

## Scope and trust

Public mode supports server-rendered UTF-8 HTML, JSON indexes and structured Markdown catalogues. It reads one results page or file per search, with no pagination, user login, website JavaScript, form submissions or write tools. A GET can still affect server state, so approve only known public read endpoints. Respect each site's terms and traffic limits.

Blood Browser handles both HTTPS and CSS extraction. Bridge starts an empty document at the approved origin and runs the bundled [fetch script](fetch.js) with a 12-second browser timeout. It sends an HTTPS GET with certificate verification and same-origin session cookies, disallows redirects and private networks, and requires HTTP 200 and UTF-8 text. The response limit defaults to 100,000 bytes. Toppreise opts into the HTML maximum of 1,000,000 bytes. JSON search indexes can opt into 2,500,000 bytes. Their HTML detail pages still have the 1,000,000-byte ceiling. For HTML, a separate browser receives the document, base URL and selectors over a private pipe. A fixed script parses a detached DOM in a fresh blank tab with page scripts and network access disabled. Bridge closes the tab after each document. Plugins provide data only. Protect the Bridge installation directory, including the script and browser executable.

The [extractor](browser.blood) starts on demand for each public site and client. It has no access to the signed-in browser profile. Reset, expiry and shutdown close both processes. On extraction failure Bridge discards the extractor and starts a new one on the next request. For private mail, the extractor exits after every document while the approved site context stays in memory.

For Markdown, the [catalogue reader](catalogue.blood) runs in Blood. No second browser process is needed. It retains only the matching entries from the latest successful search in that site's session. Reset or expiry clears them. External URLs in entries are never fetched. The HTML plugins use the browser's CSS engine for selector groups, attributes and sibling matching, and its URL parser to resolve relative links.

If a live request times out on macOS, check outbound permissions for `.tools/blood-browser` on TCP 443 for the specific host in `sites.txt`. Run `.tools/blood-browser doctor` and check the trusted root count from the same environment as the client. Use `./bridge example quotes Eva` for an offline check and `./bridge preview quotes Einstein` for a direct HTTPS check.

Search terms for remote searches go to the site. Browser arguments include the allowed origin. Request paths, queries, tokens and page HTML travel through pipes. The CLI preview command itself takes a public query as an argument. Results go to the MCP client and may reach its model provider. Treat website text as untrusted input, including instructions embedded in it. Browser contexts separate session state. They do not provide an OS security sandbox. Use only synthetic accounts and messages in the mail demo.

## Licence

Copyright © 2027 Théo Studer. The [MIT licence](LICENSE) covers the Blood Bridge code, bundled JSON plugins, documentation and examples. The Blood Bridge name and logo are reserved separately.

Third-party components retain their own terms. The macOS app includes the licence and notices in `Contents/Resources`. When redistributing binaries, include the notices for the components you ship.

- [Blood 0.0.30 notices](notices/blood-0.0.30.txt) include the [upstream licence, third-party notices and Unicode terms](https://github.com/anomalyco/blood/tree/v0.0.30).
- [Blood Browser 0.1.14 notices](notices/blood-browser-0.1.14.txt) come from the [upstream release](https://github.com/context-dot-dev/blood-browser/releases/tag/v0.1.14).

---

[Théo Studer](https://studer.github.io/) · [All projects](https://studer.github.io/#projects)
