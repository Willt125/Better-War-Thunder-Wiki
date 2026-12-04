// Reads the JSON the pipeline writes (pipeline/README.md). Set WTWIKI_DATA to
// use a different directory; the default is the repo's generated/data.
import { readFileSync } from 'node:fs';
import path from 'node:path';

// Astro runs from site/, and bundling moves this file, so paths start from the working directory.
const REPO = path.resolve(process.cwd(), '..');
export const DATA_DIR = process.env.WTWIKI_DATA ?? path.join(REPO, 'generated', 'data');
export const CONTENT_DIR = path.join(REPO, 'content');

export type Mode = 'arcade' | 'realistic' | 'simulator';
export const MODES: Mode[] = ['arcade', 'realistic', 'simulator'];
export const MODE_LABELS: Record<Mode, string> = { arcade: 'AB', realistic: 'RB', simulator: 'SB' };

export interface ModeEconomy {
  battle_rating: number;
  repair_cost: number | null;
  repair_cost_spaded: number | null;
  reward_multiplier: number | null;
}

export interface Vehicle {
  id: string;
  name: string; // plain text, for titles, search and sorting
  game_name: string; // as the game shows it, with insignia symbols
  countries: string[];
  full_name: string;
  short_name: string;
  class_name?: string;
  nation: string;
  category: string;
  rank: number;
  roles: string[];
  release_date: string | null;
  availability: string[];
  hidden_unless_owned: boolean;
  tree: { column: number; order: number; folder: string | null };
  economy: {
    rank: number;
    research_cost: number | null;
    purchase_cost: number | null;
    gold_cost: number | null;
    rp_multiplier: number | null;
    prerequisite: string | null;
    unit_class: string | null;
    modes: Record<Mode, ModeEconomy>;
    crew: {
      size: number | null;
      training_cost: number | null;
      expert_cost: number | null;
      ace_cost_gold: number | null;
      ace_cost_rp: number | null;
    };
    modifications: unknown[];
  };
}

export interface IndexEntry {
  id: string;
  name: string;
  game_name: string;
  nation: string;
  category: string;
  rank: number;
  battle_rating: Record<Mode, number>;
  roles: string[];
  availability: string[];
}

function readJson<T>(file: string): T {
  try {
    return JSON.parse(readFileSync(path.join(DATA_DIR, file), 'utf-8')) as T;
  } catch (e) {
    throw new Error(
      `Can't read ${file} from ${DATA_DIR}. Run the pipeline first (see pipeline/README.md) ` +
        `or set WTWIKI_DATA. ${(e as Error).message}`,
    );
  }
}

let index: IndexEntry[] | undefined;
export function vehicleIndex(): IndexEntry[] {
  return (index ??= readJson<IndexEntry[]>('vehicles.json'));
}

const cache = new Map<string, Vehicle>();
export function vehicle(id: string): Vehicle {
  let v = cache.get(id);
  if (!v) {
    v = readJson<Vehicle>(path.join('vehicles', `${id}.json`));
    cache.set(id, v);
  }
  return v;
}

export interface NameSymbol {
  code_point: string;
  shape: string | null;
  meaning: string | null;
  label: string;
}

export interface Meta {
  datamine_version: string;
  datamine_date: string | null;
  as_of: string;
  vehicle_count: number;
  name_symbols: Record<string, NameSymbol>;
  symbol_font: string | null;
}

let metaCache: Meta | undefined;
export function meta(): Meta {
  return (metaCache ??= readJson<Meta>('meta.json'));
}

export function readDataFile(rel: string): Buffer {
  return readFileSync(path.join(DATA_DIR, rel));
}

// Display helpers
export const NATIONS: Record<string, string> = {
  usa: 'USA', germany: 'Germany', ussr: 'USSR', britain: 'Great Britain', japan: 'Japan',
  china: 'China', italy: 'Italy', france: 'France', sweden: 'Sweden', israel: 'Israel',
};
export const nationName = (n: string) => NATIONS[n] ?? n.charAt(0).toUpperCase() + n.slice(1);
export const RANKS = ['I', 'II', 'III', 'IV', 'V', 'VI', 'VII', 'VIII', 'IX', 'X'];
export const rankNumeral = (r: number) => RANKS[r - 1] ?? String(r);
export const br = (x: number) => x.toFixed(1);
export const num = (x: number | null | undefined) => (x == null ? '—' : x.toLocaleString('en-US'));
export const label = (s: string) => s.replaceAll('_', ' ');
