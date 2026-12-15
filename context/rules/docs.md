---
paths:
  - "docs/**"
  - "docs-site/**"
---

# Documentation

Fumadocs builds the site from the files in `docs/`, so the folder layout and the `meta.json` files decide what the site looks like.

- Every `.md` file becomes a page. The path is the URL: `docs/team/RetrospectiveBoard.md` is served at `/docs/team/RetrospectiveBoard/`.
- The first heading in a file is the page title. Do not add frontmatter for it, and start every file with a heading.
- `docs/index.md` is the start page at `/docs/`; the site root redirects to it. It links to every page, so update it when you add, move, rename or remove one.
- Each folder is a collapsible group in the sidebar. A folder needs a `meta.json` with `title`, `defaultOpen` and `pages`.
- `pages` sets the sidebar order and lists file names without `.md`. The `"..."` entry stands for every page that is not listed, so a new file shows up at the bottom of its group. Add it to `pages` when it belongs somewhere else in the order.
- `docs/meta.json` lists the start page and the folders, without `"..."`. Add a new folder or top-level page to it, otherwise it is left out of the sidebar.
- Link between pages with relative file paths that include `.md`, e.g. `[Meeting Notes](./team/INNERGAMES-Meeting-Notes.md)`.
- Moving or renaming a file changes its URL and breaks links people have shared. Do it only when asked, and fix the links in `docs/` and the entries in `meta.json` in the same change.
- After changing the structure, run `npm run build` in `docs-site/` and check that it succeeds.
- The site is a static export: a change is live only after the site is rebuilt and deployed.
