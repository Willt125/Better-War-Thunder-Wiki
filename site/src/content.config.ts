// Community articles in content/vehicles/<vehicle id>.md. Placeholders are
// filled from that vehicle's generated data before the Markdown is rendered.
import { defineCollection } from 'astro:content';
import type { Loader } from 'astro/loaders';
import { z } from 'astro/zod';
import { readdirSync, readFileSync } from 'node:fs';
import path from 'node:path';
import { parse as parseYaml } from 'yaml';
import { CONTENT_DIR, vehicle, vehicleIndex } from './lib/data';
import { fillPlaceholders } from './lib/placeholders';

const FRONTMATTER = /^---\r?\n([\s\S]*?)\r?\n---\r?\n?/;

function vehicleArticles(): Loader {
  const dir = path.join(CONTENT_DIR, 'vehicles');
  return {
    name: 'vehicle-articles',
    load: async ({ store, parseData, renderMarkdown, generateDigest, watcher }) => {
      const load = async () => {
        store.clear();
        const publicIds = new Set(vehicleIndex().map((v) => v.id));
        for (const file of readdirSync(dir).filter((f) => f.endsWith('.md')).sort()) {
          const id = file.slice(0, -3);
          const source = `content/vehicles/${file}`;
          if (!publicIds.has(id)) {
            throw new Error(`${source}: "${id}" isn't the ID of a released vehicle`);
          }
          const raw = readFileSync(path.join(dir, file), 'utf-8');
          const fm = raw.match(FRONTMATTER);
          const data = await parseData({ id, data: fm ? (parseYaml(fm[1]) ?? {}) : {} });
          const body = fillPlaceholders(fm ? raw.slice(fm[0].length) : raw, vehicle(id), source);
          store.set({ id, data, body, digest: generateDigest(raw), rendered: await renderMarkdown(body) });
        }
      };
      await load();
      watcher?.add(dir);
      watcher?.on('change', (f) => f.startsWith(dir) && load());
    },
  };
}

export const collections = {
  vehicles: defineCollection({
    loader: vehicleArticles(),
    schema: z.object({
      vehicle: z.string().optional(), // set by the CMS; the file name is what counts
    }),
  }),
};
