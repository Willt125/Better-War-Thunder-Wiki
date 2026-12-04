// The game's symbol font, cut down by the pipeline to the symbols used in
// vehicle names. It's Gaijin's: generated at build time, never committed.
import type { APIRoute } from 'astro';
import { meta, readDataFile } from '../../lib/data';

export const GET: APIRoute = () => {
  const font = meta().symbol_font;
  return new Response(font ? new Uint8Array(readDataFile(font)) : new Uint8Array(), {
    headers: { 'Content-Type': 'font/woff' },
  });
};
