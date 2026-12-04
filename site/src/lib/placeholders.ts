// Placeholders in article prose, filled from the generated data at build time.
//
//   {{stat:br.realistic}}   → 13.0
//   {{stat:repair.arcade}}  → 4,712
//
// Contributors write placeholders instead of numbers so articles stay right
// when the game changes. An unknown placeholder fails the build.
import { br, MODES, num, rankNumeral, type Vehicle } from './data';

type Getter = (v: Vehicle) => string;

const STATS: Record<string, { get: Getter; help: string }> = {
  name: { get: (v) => v.name, help: 'Vehicle name' },
  rank: { get: (v) => rankNumeral(v.rank), help: 'Rank, as a Roman numeral' },
  research_cost: { get: (v) => num(v.economy.research_cost), help: 'Research cost (RP)' },
  purchase_cost: { get: (v) => num(v.economy.purchase_cost), help: 'Purchase cost (SL)' },
  crew: { get: (v) => num(v.economy.crew.size), help: 'Crew size' },
};
for (const m of MODES) {
  STATS[`br.${m}`] = { get: (v) => br(v.economy.modes[m].battle_rating), help: `Battle rating (${m})` };
  STATS[`repair.${m}`] = { get: (v) => num(v.economy.modes[m].repair_cost), help: `Repair cost, stock (${m})` };
  STATS[`repair_spaded.${m}`] = {
    get: (v) => num(v.economy.modes[m].repair_cost_spaded),
    help: `Repair cost, fully upgraded (${m})`,
  };
  STATS[`reward.${m}`] = {
    get: (v) => (v.economy.modes[m].reward_multiplier == null ? '—' : `×${v.economy.modes[m].reward_multiplier}`),
    help: `SL reward multiplier (${m})`,
  };
}

export const STAT_KEYS = Object.fromEntries(Object.entries(STATS).map(([k, s]) => [k, s.help]));

const PLACEHOLDER = /\{\{\s*([a-z]+):([a-z0-9_.]+)\s*\}\}/g;

export class PlaceholderError extends Error {}

export function fillPlaceholders(text: string, v: Vehicle, source: string): string {
  return text.replace(PLACEHOLDER, (whole, kind: string, key: string) => {
    if (kind === 'stat' && key in STATS) return STATS[key].get(v);
    throw new PlaceholderError(`${source}: unknown placeholder ${whole}`);
  });
}
