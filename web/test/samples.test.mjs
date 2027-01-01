import { describe, it, expect } from 'vitest';
import NAMES from '../engine/names.json' with { type: 'json' };
import { useNameData } from '../engine/names.mjs';
import { stripText } from '../engine/index.mjs';
import { sample, SAMPLES } from '../samples.mjs';

useNameData(NAMES);

// The website's made-up examples: whatever the dice give, piistrip must
// take every invented detail out, or the example shows the tool failing.

/** A repeatable source of random numbers, so a failure can be run again. @param {number} seed */
function seeded(seed) {
	let s = seed >>> 0;
	return () => {
		s = (s + 0x6d2b79f5) >>> 0;
		let t = Math.imul(s ^ (s >>> 15), 1 | s);
		t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
		return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
	};
}

/** What must be gone from each example, by kind of label it becomes. */
const MUST_FIND = {
	usa: ['US SSN', 'Date of birth', 'Address', 'Phone', 'Email', 'Name 2'],
	za: ['SA ID', 'Address', 'Bank account', 'Phone', 'Email', 'Name 2'],
	uk: ['NHS number', 'UK NI number', 'Address', 'Sort code', 'Bank account', 'Phone 2', 'Name 2'],
	eu: ['Tax number', 'IBAN', 'Address 3', 'Phone 2', 'National ID', 'Name 4'],
	ie: ['National ID', 'Address', 'IBAN', 'Phone 2', 'Name 2'],
	ch: ['National ID', 'Date of birth', 'Address', 'IBAN', 'Phone 2', 'Name 2'],
	dev: ['Email', 'IP address 2', 'MAC address', 'Location', 'Secret 3'],
};

describe('made-up examples', () => {
	it.each(Object.keys(SAMPLES).flatMap((region) => Array.from({length: 200}, (_, seed) => [region, seed])))('%s, dice %i: every invented detail is taken out', async (region, seed) => {
		const text = sample(/** @type {keyof typeof SAMPLES} */ (region), seeded(Number(seed)));
		const stripped = (await stripText(text)).text;
		for (const label of MUST_FIND[region]) expect(stripped, text).toContain(`[${label}${/\d$/.test(label) ? '' : ' 1'}]`);
		// No run of five or more digits is left: every number in an example is a personal one.
		expect(stripped.replace(/^2027-01-01.*?login/m, 'login'), text).not.toMatch(/\d{5}/);
	});

	it('makes a different example on each click', () => {
		const made = new Set(Array.from({length: 20}, () => sample('usa')));
		expect(made.size).toBeGreaterThan(15);
	});
});
