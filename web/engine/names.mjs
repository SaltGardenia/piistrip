/*
 *
 *	Copyright (c) 2026 Capitol Hill Consulting (Proprietary) Limited.
 *	SPDX-License-Identifier: MIT
 *
 *	What piistrip knows about names, for the name finders in detect.mjs:
 *	about 5,400 first names, 40,000 surnames, which of them are everyday
 *	words too ("Will", "Sales"), and a scorer of how name-like a word the
 *	lists do not have looks from its letters ("Oyelaran" yes, "Quarterly"
 *	no). The data is src/piistrip/names.json, which the Python version
 *	reads too; the caller hands it in with useNameData().
 *
 */

/**
 * @typedef {{first: string, surnames: string, ambiguous: string, scorer: {buckets: number, scale: number, bias: number, weights: string}}} NameData
 */

/** @type {{first: Set<string>, surnames: Set<string>, ambiguous: Set<string>, weights: Int8Array, scale: number, bias: number, buckets: number}|null} */
let lists = null;

/**
 * Take the name data in. The finders refuse to run before this: finding no
 * names because the lists were missing would look like a clean file.
 *
 * @param {NameData} data
 */
export function useNameData(data) {
	const raw = atob(data.scorer.weights);
	const weights = new Int8Array(raw.length);
	for (let i = 0; i < raw.length; i++) weights[i] = (raw.charCodeAt(i) << 24) >> 24;
	lists = {
		first: new Set(data.first.split('|')),
		surnames: new Set(data.surnames.split('|')),
		ambiguous: new Set(data.ambiguous.split('|')),
		weights,
		scale: data.scorer.scale,
		bias: data.scorer.bias,
		buckets: data.scorer.buckets,
	};
}

/** Whether the name data is in. */
export const hasNameData = () => lists !== null;

function need() {
	if (!lists) throw new Error('The list of names has not loaded. Load it with loadNames() first.');
	return lists;
}

/** @param {string} word */
const plain = (word) => word.toLowerCase().replace(/[.’']/g, '');

/**
 * A word without its accents: the lists have "muller" and "garcia" for
 * "Müller" and "García". Looked up only when the word as written is not listed.
 *
 * @param {string} word
 */
const unaccented = (word) => word.normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/ß/g, 'ss');

/**
 * What the lists say a word is: a first name, a surname, both, and whether
 * it is also an everyday word, so a sentence may mean the word.
 *
 * @param {string} word
 * @returns {{first: boolean, surname: boolean, word: boolean}}
 */
export function nameKind(word) {
	const {first, surnames, ambiguous} = need();
	const w = plain(word);
	const u = unaccented(w);
	return {first: first.has(w) || first.has(u), surname: surnames.has(w) || surnames.has(u), word: ambiguous.has(w)};
}

/**
 * FNV-1a over the UTF-16 code units, as the script that built the data hashes
 * when it trains the scorer.
 *
 * @param {string} s
 */
function fnv(s) {
	let h = 0x811c9dc5;
	for (let i = 0; i < s.length; i++) {
		h ^= s.charCodeAt(i);
		h = Math.imul(h, 0x01000193) >>> 0;
	}
	return h >>> 0;
}

/**
 * How name-like a word looks from its letters, 0 to 1: the scorer, a
 * logistic regression over the word's 2- to 4-letter pieces, trained on
 * the name lists against dictionary words. About 9 in 10 right on words it
 * never saw, so it only ever adds to other signs, never decides alone.
 *
 * @param {string} word
 */
export function nameLikeness(word) {
	const {weights, scale, bias, buckets} = need();
	const w = '^' + plain(word) + '$';
	let z = bias;
	for (let n = 2; n <= 4; n++) {
		for (let i = 0; i + n <= w.length; i++) z += (weights[fnv(w.slice(i, i + n)) % buckets] ?? 0) * scale;
	}
	return 1 / (1 + Math.exp(-z));
}
