/*
 *	Copyright (c) 2026 Capitol Hill Consulting (Proprietary) Limited.
 *	SPDX-License-Identifier: MIT
 *
 *	The checks the rules in rules.json name: each takes the text a pattern
 *	matched and says whether it really is that kind of detail (a check
 *	digit, a valid date, a sensible range). A match that fails is dropped.
 *
 *	Kept line for line with src/piistrip/checks.py.
 */

/** @param {string} s */
const digits = (s) => s.replace(/\D/g, '');

/**
 * The Luhn check, on a string of digits (card numbers, SA ID numbers).
 *
 * @param {string} d
 */
export function luhn(d) {
	let sum = 0;
	for (let i = 0; i < d.length; i++) {
		let n = Number(d[d.length - 1 - i]);
		if (i % 2 === 1) { n *= 2; if (n > 9) n -= 9; }
		sum += n;
	}
	return d.length > 0 && sum % 10 === 0;
}

/**
 * A South African ID number: YYMMDD, four digits, citizenship 0–2, a digit,
 * and a Luhn check digit.
 *
 * @param {string} digits 13 digits
 */
export function isSaId(digits) {
	if (!/^\d{13}$/.test(digits)) return false;
	const month = Number(digits.slice(2, 4));
	const day = Number(digits.slice(4, 6));
	if (month < 1 || month > 12 || day < 1 || day > 31) return false;
	if (!'012'.includes(digits[10] ?? '')) return false;
	return luhn(digits);
}

/**
 * An NHS number (England, Wales, Isle of Man): ten digits, modulus-11 check.
 * Numbers are issued from 4xx and 6xx–7xx; that keeps a random ten-digit
 * reference from passing one time in eleven.
 *
 * @param {string} digits 10 digits
 */
export function isNhsNumber(digits) {
	if (!/^[467]\d{9}$/.test(digits)) return false;
	let sum = 0;
	for (let i = 0; i < 9; i++) sum += Number(digits[i]) * (10 - i);
	const check = 11 - (sum % 11);
	if (check === 10) return false;
	return (check === 11 ? 0 : check) === Number(digits[9]);
}

/**
 * An IBAN: country, two check digits, the account; mod-97 of the
 * rearranged number is 1.
 *
 * @param {string} iban without spaces, upper case
 */
export function isIban(iban) {
	if (!/^[A-Z]{2}\d{2}[A-Z0-9]{11,30}$/.test(iban)) return false;
	const moved = iban.slice(4) + iban.slice(0, 4);
	let rest = 0;
	for (const ch of moved) {
		const n = ch >= 'A' ? String(ch.charCodeAt(0) - 55) : ch;
		for (const d of n) rest = (rest * 10 + Number(d)) % 97;
	}
	return rest === 1;
}

/**
 * A UK National Insurance number: two letters (not D, F, I, Q, U or V; the
 * second not O; not BG, GB, KN, NK, NT, TN or ZZ), six digits, A–D.
 *
 * @param {string} ni without spaces, upper case
 */
export function isUkNi(ni) {
	if (!/^[A-CEGHJ-PR-TW-Z][A-CEGHJ-NPR-TW-Z]\d{6}[A-D]$/.test(ni)) return false;
	return !['BG', 'GB', 'KN', 'NK', 'NT', 'TN', 'ZZ'].includes(ni.slice(0, 2));
}

/** @param {number} n @param {number} low @param {number} high */
const between = (n, low, high) => n >= low && n <= high;

/** Sum of each digit times its weight. @param {string} d @param {number[]} weights */
const weighted = (d, weights) => weights.reduce((sum, w, i) => sum + w * Number(d[i]), 0);

const DNI_LETTERS = 'TRWAGMYFPDXBNJZSQVHLCKE';
const CF_ODD = [1, 0, 5, 7, 9, 13, 15, 17, 19, 21, 2, 4, 18, 20, 11, 3, 6, 8, 12, 14, 16, 10, 22, 25, 24, 23];
const VIN_WEIGHTS = [8, 7, 6, 5, 4, 3, 2, 10, 0, 9, 8, 7, 6, 5, 4, 3, 2];
// Verhoeff's tables, row after row: multiplication in the group D5, and the permutation.
const VERHOEFF_D = [...'0123456789123406789523401789563401289567401239567859876043216598710432765982104387659321049876543210'].map(Number);
const VERHOEFF_P = [...'01234567891576283094580379614289160437257046913258365840972146308529719431052876'].map(Number);
const EIN_PREFIXES = new Set('01 02 03 04 05 06 10 11 12 13 14 15 16 20 21 22 23 24 25 26 27 30 31 32 33 34 35 36 37 38 39 40 41 42 43 44 45 46 47 48 50 51 52 53 54 55 56 57 58 59 60 61 62 63 64 65 66 67 68 71 72 73 74 75 76 77 80 81 82 83 84 85 86 87 88 90 91 92 93 94 95 98 99'.split(' '));

/** @type {Record<string, (value: string) => boolean>} */
export const CHECKS = {
	sa_id: (v) => isSaId(digits(v)),
	nhs: (v) => isNhsNumber(digits(v)),
	iban: (v) => isIban(v.replace(/ /g, '')),
	// A card: 13 to 19 digits that pass Luhn, and not a South African ID (which passes it too).
	card: (v) => { const d = digits(v); return d.length >= 13 && d.length <= 19 && luhn(d) && !isSaId(d); },
	uk_ni: (v) => isUkNi(v.replace(/ /g, '').toUpperCase()),
	// A phone number written in full: it starts with +, 0 or (0, and has 9 to 15 digits.
	phone_lead: (v) => { const d = digits(v); return (v.startsWith('+') || v.startsWith('0') || v.startsWith('(0')) && d.length >= 9 && d.length <= 15; },
	has_digit: (v) => /\d/.test(v),

	phone_digits: (v) => { const n = digits(v).length; return n >= 9 && n <= 15; },

	// After a label ("Phone:", "Fax:") a shorter, local number counts too.
	phone_loose: (v) => { const n = digits(v).length; return n >= 7 && n <= 18; },

	luhn: (v) => { const d = digits(v); return d.length >= 12 && d.length <= 19 && luhn(d); },

	// Area 000, 666 and 900-999 are never issued; nor group 00 or serial 0000.
	us_ssn: (v) => {
		const d = digits(v);
		if (d.length !== 9) return false;
		const area = Number(d.slice(0, 3));
		return area !== 0 && area !== 666 && area < 900 && d.slice(3, 5) !== '00' && d.slice(5) !== '0000';
	},

	us_ein: (v) => EIN_PREFIXES.has(v.slice(0, 2)),


	// Two decimal numbers: the first within 90 either way, the second within 180.
	// Without a degree sign or N, S, E, W it needs four decimals, or "1.250, 2.500" would pass.
	gps: (v) => {
		const n = v.match(/[-+]?\d+\.\d+/g) ?? [];
		if (n.length !== 2 || Math.abs(Number(n[0])) > 90 || Math.abs(Number(n[1])) > 180) return false;
		return /[°NSEW]/.test(v) || n.every((x) => (x.split('.')[1] ?? '').length >= 4);
	},

	// Not a placeholder ("${PASSWORD}", "<token>") and not a plain word ("required").
	secretish: (v) => !/^[$<{%[(*]/.test(v) && !/^\*+$/.test(v) && (/\d/.test(v) || /[^A-Za-z0-9]/.test(v) || (/[a-z]/.test(v) && /[A-Z]/.test(v.slice(1)))),

	// At least two groups and a digit, so "a::b" in code is not an address.
	ipv6: (v) => v.split(':').filter(Boolean).length >= 2 && /\d/.test(v),

	// Germany's tax ID: in the first ten digits exactly one digit comes two or three times, then a check digit.
	de_steuer_id: (v) => {
		const d = digits(v);
		if (d.length !== 11) return false;
		const counts = new Map();
		for (const c of d.slice(0, 10)) counts.set(c, (counts.get(c) ?? 0) + 1);
		const repeats = [...counts.values()].filter((n) => n > 1);
		if (repeats.length !== 1 || (repeats[0] ?? 0) > 3) return false;
		let product = 10;
		for (const c of d.slice(0, 10)) {
			let sum = (Number(c) + product) % 10;
			if (sum === 0) sum = 10;
			product = (sum * 2) % 11;
		}
		const check = 11 - product;
		return (check === 10 ? 0 : check) === Number(d[10]);
	},

	// France's social security number: 13 characters and a two-digit key, 97 minus the number modulo 97.
	fr_nir: (v) => {
		const s = v.replace(/ /g, '').toUpperCase().replace('2A', '19').replace('2B', '18');
		if (!/^\d{15}$/.test(s)) return false;
		return 97 - (Number(s.slice(0, 13)) % 97) === Number(s.slice(13));
	},

	es_dni: (v) => {
		const s = v.replace(/[ -]/g, '').toUpperCase();
		return DNI_LETTERS[Number(s.slice(0, 8)) % 23] === s[8];
	},

	es_nie: (v) => {
		const s = v.replace(/[ -]/g, '').toUpperCase();
		return DNI_LETTERS[Number('XYZ'.indexOf(s[0] ?? '') + s.slice(1, 8)) % 23] === s[8];
	},

	it_cf: (v) => {
		const s = v.toUpperCase();
		let sum = 0;
		for (let i = 0; i < 15; i++) {
			const c = s.charCodeAt(i);
			const n = c <= 57 ? c - 48 : c - 65;
			// Counted from one, the odd places use the table (digits as A to J).
			sum += i % 2 === 0 ? (CF_ODD[n] ?? 0) : n;
		}
		return String.fromCharCode(65 + (sum % 26)) === s[15];
	},

	pl_pesel: (v) => {
		const d = digits(v);
		const month = Number(d.slice(2, 4)) % 20;
		const day = Number(d.slice(4, 6));
		if (month < 1 || month > 12 || day < 1 || day > 31) return false;
		return (10 - (weighted(d, [1, 3, 7, 9, 1, 3, 7, 9, 1, 3]) % 10)) % 10 === Number(d[10]);
	},

	// Sweden: YYMMDD-NNNN with a Luhn check. Denmark: DDMMYY-NNNN, a real date.
	se_dk: (v) => {
		const d = digits(v).slice(-10);
		const [a, b, c] = [Number(d.slice(0, 2)), Number(d.slice(2, 4)), Number(d.slice(4, 6))];
		const swedish = between(b, 1, 12) && (between(c, 1, 31) || between(c, 61, 91)) && luhn(d);
		const danish = digits(v).length === 10 && v.includes('-') && between(a, 1, 31) && between(b, 1, 12);
		return swedish || danish;
	},

	ie_pps: (v) => {
		const s = v.toUpperCase();
		const second = s[8] === undefined || s[8] === 'W' ? 0 : s.charCodeAt(8) - 64;
		const sum = weighted(s, [8, 7, 6, 5, 4, 3, 2]) + second * 9;
		return 'WABCDEFGHIJKLMNOPQRSTUV'[sum % 23] === s[7];
	},

	// Belgium: 97 minus the first nine digits modulo 97; born from 2000, with a 2 in front.
	be_nn: (v) => {
		const d = digits(v);
		const base = Number(d.slice(0, 9));
		const check = Number(d.slice(9));
		return 97 - (base % 97) === check || 97 - ((2000000000 + base) % 97) === check;
	},

	// Canada's social insurance number: nine digits with a Luhn check; none starts with 0 or 8.
	ca_sin: (v) => { const d = digits(v); return d.length === 9 && d[0] !== '0' && d[0] !== '8' && luhn(d); },

	// Australia's tax file number: nine digits, weighted, divisible by 11.
	au_tfn: (v) => { const d = digits(v); return d.length === 9 && weighted(d, [1, 4, 3, 7, 5, 8, 6, 9, 10]) % 11 === 0; },

	// Australia's Medicare card: the ninth digit checks the first eight.
	au_medicare: (v) => { const d = digits(v); return d.length >= 10 && weighted(d, [1, 3, 7, 9, 1, 3, 7, 9]) % 10 === Number(d[8]); },

	// India's Aadhaar: twelve digits with a Verhoeff check.
	verhoeff: (v) => {
		const d = digits(v);
		if (d.length !== 12) return false;
		let c = 0;
		for (let i = 0; i < d.length; i++) c = VERHOEFF_D[c * 10 + (VERHOEFF_P[(i % 8) * 10 + Number(d[d.length - 1 - i])] ?? 0)] ?? 0;
		return c === 0;
	},

	// A vehicle's VIN: the ninth character checks the other sixteen (North American cars; many others follow it).
	vin: (v) => {
		let sum = 0;
		for (let i = 0; i < 17; i++) {
			const at = '0123456789.ABCDEFGH..JKLMN.P.R..STUVWXYZ'.indexOf(v[i] ?? '');
			sum += (at % 10) * (VIN_WEIGHTS[i] ?? 0);
		}
		return '0123456789X'[sum % 11] === v[8];
	},

	// The Netherlands: the "eleven test".
	nl_bsn: (v) => {
		const d = digits(v);
		return d.length === 9 && Number(d) > 0 && (weighted(d, [9, 8, 7, 6, 5, 4, 3, 2]) - Number(d[8])) % 11 === 0;
	},

	// Switzerland: the AHV / AVS number is 13 digits that start with 756 and end in an EAN-13 check digit.
	ch_ahv: (v) => {
		const d = digits(v);
		return d.length === 13 && d.startsWith('756') && (10 - (weighted(d, [1, 3, 1, 3, 1, 3, 1, 3, 1, 3, 1, 3]) % 10)) % 10 === Number(d[12]);
	},

	// Switzerland: a company number (UID) is nine digits; the last is 11 minus the weighted sum modulo 11.
	ch_uid: (v) => {
		const d = digits(v);
		const check = d.length === 9 ? (11 - (weighted(d, [5, 4, 3, 2, 7, 6, 5, 4]) % 11)) % 11 : 10;
		return check !== 10 && check === Number(d[8]);
	},

	// Portugal: nine digits, never starting with 0 (4 is in use: 45 is a person who lives abroad), and a last digit of 11 minus the
	// weighted sum of the other eight modulo 11, taken as zero below a remainder of two.
	pt_nif: (v) => {
		const d = digits(v);
		if (d.length !== 9 || d[0] === '0') return false;
		const remainder = weighted(d, [9, 8, 7, 6, 5, 4, 3, 2]) % 11;
		return (remainder < 2 ? 0 : 11 - remainder) === Number(d[8]);
	},
};
