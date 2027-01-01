/*
 *	Copyright (c) 2026 Capitol Hill Consulting (Proprietary) Limited.
 *	SPDX-License-Identifier: MIT
 *
 *	Rewrites the expected answers in ../cases/cases.json from the browser
 *	version. Both versions are then tested against that file, so they cannot
 *	drift apart: web/test/cases.test.mjs and tests/test_cases.py.
 *
 *	Run it after a deliberate change to the rules, read the difference it
 *	makes to cases.json, then make the same change in the Python version:
 *
 *	  node scripts/update-cases.mjs            rewrite the answers
 *	  node scripts/update-cases.mjs more.txt   also add each line of more.txt
 *	                                           as a new case (\n for a line break)
 */

import { readFileSync, writeFileSync } from 'node:fs';
import { syncData } from './sync-data.mjs';

syncData();
// Loaded after the copy above: a plain import would run first.
const { detect } = await import('../engine/detect.mjs');
const { useNameData } = await import('../engine/names.mjs');
const { assignLabels, buildMatchers, entitiesFrom, replaceAll } = await import('../engine/pseudonymise.mjs');

const here = (path) => new URL(path, import.meta.url);
useNameData(JSON.parse(readFileSync(here('../engine/names.json'), 'utf8')));

/** @param {string} text */
export function answer(text) {
	const findings = detect(text);
	const entities = entitiesFrom(findings);
	const {labels} = assignLabels(entities);
	return {text, findings: findings.map((f) => [f.type, f.value]), stripped: replaceAll(text, buildMatchers(entities, labels))};
}

const file = here('../../cases/cases.json');
const texts = JSON.parse(readFileSync(file, 'utf8')).map((c) => c.text);
if (process.argv[2]) {
	for (const line of readFileSync(process.argv[2], 'utf8').split('\n')) {
		if (line.trim()) texts.push(line.replace(/\\n/g, '\n').replace(/\\t/g, '\t'));
	}
}
const unique = [...new Set(texts)];
writeFileSync(file, JSON.stringify(unique.map(answer), null, 1) + '\n');
console.log(`${unique.length} cases written`);
