# Site

The wiki's website, built with [Astro](https://astro.build) from the pipeline's JSON and the articles in [`content/`](../content).

## Run it locally

Build the data first (see [`pipeline/README.md`](../pipeline/README.md)), then:

```sh
cd site
npm install
npm run dev      # http://localhost:4321/Better-War-Thunder-Wiki/
npm run build    # static site in dist/
```

The data is read from `../generated/data`; set `WTWIKI_DATA` to use another directory. `SITE_URL` and `BASE_PATH` change where the site expects to be served from (the default is GitHub Pages at `/Better-War-Thunder-Wiki/`).

## Vehicle names

Names are shown as the game shows them: insignia symbols in names (`␗IS-2`) are drawn with the game's symbol font, which the pipeline cuts down and the site serves as `fonts/wt-symbols.woff`. Only those code points use it (`unicode-range`). Each symbol has a hover label and screen-reader text from `pipeline/config/name_markers.toml`. Page titles use the plain name.

## Articles and placeholders

A vehicle's guide is `content/vehicles/<vehicle id>.md`. Write placeholders instead of numbers from the game; they're filled in from the data when the site is built:

| Placeholder | Value |
|---|---|
| `{{stat:name}}` | Vehicle name |
| `{{stat:rank}}` | Rank (Roman numeral) |
| `{{stat:br.arcade}}`, `br.realistic`, `br.simulator` | Battle rating |
| `{{stat:repair.<mode>}}`, `repair_spaded.<mode>` | Repair cost, stock and fully upgraded |
| `{{stat:reward.<mode>}}` | SL reward multiplier |
| `{{stat:research_cost}}`, `purchase_cost` | Research (RP) and purchase (SL) cost |
| `{{stat:crew}}` | Crew size |

The list lives in [`src/lib/placeholders.ts`](src/lib/placeholders.ts). The build fails on an unknown placeholder, or on an article whose file name isn't the ID of a released vehicle.

## Editing in the browser

`/admin/` runs [Sveltia CMS](https://github.com/sveltia/sveltia-cms) ([`public/admin/config.yml`](public/admin/config.yml)). Every save opens a pull request; people without write access to the repo edit in their own fork. Signing in with GitHub needs the [sveltia-cms-auth](https://github.com/sveltia/sveltia-cms-auth) helper on Cloudflare Workers, set up with a GitHub **OAuth app** (its GitHub App option doesn't support edits from forks). Until then, sign in with a personal access token.

## Deployment

[`.github/workflows/site.yml`](../.github/workflows/site.yml) builds the data and the site for every push and pull request, checks articles for unreleased vehicles, and deploys `main` to GitHub Pages.
