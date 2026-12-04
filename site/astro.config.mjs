// @ts-check
import { defineConfig } from 'astro/config';

// Served from GitHub Pages at https://willt125.github.io/Better-War-Thunder-Wiki/.
// SITE_URL and BASE_PATH override this, e.g. for a custom domain or Cloudflare Pages.
export default defineConfig({
  site: process.env.SITE_URL ?? 'https://willt125.github.io',
  base: process.env.BASE_PATH ?? '/Better-War-Thunder-Wiki',
  trailingSlash: 'always',
});
