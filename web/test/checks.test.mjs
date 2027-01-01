import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import { CHECKS } from '../engine/checks.mjs';

// The checks are written twice, here and in Python. cases/checks.json holds
// values each check takes and refuses; tests/test_checks.py holds the
// Python version to the same file. Rewrite it with scripts/update-checks.mjs.
const VALUES = JSON.parse(readFileSync(new URL('../../cases/checks.json', import.meta.url), 'utf8'));

/**
 * The values of one check: those found in the shared cases and those added by hand.
 *
 * @param {string} name
 * @param {'good'|'bad'} list
 * @returns {string[]}
 */
const all = (name, list) => [...VALUES[name][list], ...(VALUES[name].by_hand?.[list] ?? [])];

describe('shared check values', () => {
	it('has a taken and a refused value for every check there is', () => {
		expect(Object.keys(VALUES).sort()).toEqual(Object.keys(CHECKS).sort());
		for (const name of Object.keys(VALUES)) {
			expect(all(name, 'good').length, name).toBeGreaterThan(0);
			expect(all(name, 'bad').length, name).toBeGreaterThan(0);
		}
	});

	it.each(Object.keys(VALUES))('%s takes and refuses the same values as the Python version', (name) => {
		for (const value of all(name, 'good')) expect(CHECKS[name](value), value).toBe(true);
		for (const value of all(name, 'bad')) expect(CHECKS[name](value), value).toBe(false);
	});
});
