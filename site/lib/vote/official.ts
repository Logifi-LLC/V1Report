import fs from 'node:fs';
import path from 'node:path';
import type { GaugeId } from './scoring';

export type OfficialScores = Record<GaugeId, number>;

/**
 * Read official gauge scores from the published latest.json.
 * Injected in tests; production reads the file next to the site build.
 */
export function readOfficialScores(
  cwd: string = process.cwd()
): OfficialScores {
  const dataPath = path.join(cwd, 'public', 'data', 'latest.json');
  const raw = fs.readFileSync(dataPath, 'utf-8');
  const data = JSON.parse(raw) as {
    majors?: { score?: number | null };
    regionals?: { score?: number | null };
  };

  const majors = data.majors?.score;
  const regionals = data.regionals?.score;

  if (
    typeof majors !== 'number' ||
    !Number.isFinite(majors) ||
    typeof regionals !== 'number' ||
    !Number.isFinite(regionals)
  ) {
    throw new Error('latest.json is missing finite Majors/Regionals scores');
  }

  return { majors, regionals };
}
