import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import NAMES from '../engine/names.json' with { type: 'json' };
import { detect } from '../engine/detect.mjs';
import { stripText } from '../engine/index.mjs';
import { useNameData } from '../engine/names.mjs';

// The shared cases: the browser version must give the answers in
// cases/cases.json, and tests/test_cases.py holds the Python version to the
// same file. After a deliberate change to the rules, rewrite the answers
// with scripts/update-cases.mjs and make the same change in Python.
useNameData(NAMES);
const CASES = JSON.parse(readFileSync(new URL('../../cases/cases.json', import.meta.url), 'utf8'));

describe('shared cases', () => {
	it('has cases', () => {
		expect(CASES.length).toBeGreaterThan(100);
	});

	it.each(CASES.map((c) => [c.text.slice(0, 40), c]))('%s', async (_name, c) => {
		expect(detect(c.text, null, c.options ?? {}).map((f) => [f.type, f.value])).toEqual(c.findings);
		expect((await stripText(c.text, null, c.options ?? {})).text).toBe(c.stripped);
	});
});
