import type {Rect} from './types';

export const ACCENT = '#F2B53A'; // brand gold: card rule, end card

/**
 * Caption palette. Every clip gets a KEY colour (cycled by clip order) and a PARTNER colour; the
 * highlight bars alternate key / partner page by page, the support caps take the key colour, the
 * serif voice takes a light tint of it, and claims carry a hard key-coloured offset shadow.
 * All are bright enough to hold ink-black knocked-out text and to sit on the black gradient.
 */
export const PALETTE = ['#FF3D8B', '#2EE6FF', '#C8FF3A', '#F2B53A', '#A07CFF', '#FF7A2F'];
export const keyColour = (clipIndex: number) => PALETTE[(clipIndex * 2) % PALETTE.length];
export const partnerColour = (clipIndex: number) => PALETTE[(clipIndex * 2 + 1) % PALETTE.length];
export const tint = (hex: string, amt: number) => {
	const n = parseInt(hex.slice(1), 16);
	const mix = (c: number) => Math.round(c + (255 - c) * (1 - amt));
	return `rgb(${mix((n >> 16) & 255)}, ${mix((n >> 8) & 255)}, ${mix(n & 255)})`;
};
export const INK = '#0A0A0C'; // knocked-out text on the bar
export const VOICE = '#F4EEE4';

export const CLAIM_FAMILY = 'RXClaim'; // Archivo variable (wght 100-900, wdth 62-125)
export const SERIF_FAMILY = 'RXSerif'; // Instrument Serif Italic
export const MONO_FAMILY = 'RXMono'; // JetBrains Mono variable

export const clamp = (v: number, a = 0, b = 1) => Math.min(b, Math.max(a, v));
export const lerp = (a: number, b: number, t: number) => a + (b - a) * t;

export const easeInOutCos = (p: number) => 0.5 - 0.5 * Math.cos(Math.PI * clamp(p));
export const easeOutExpo = (p: number) => (p >= 1 ? 1 : 1 - Math.pow(2, -10 * clamp(p)));
export const easeOutCubic = (p: number) => 1 - Math.pow(1 - clamp(p), 3);
export const easeOutQuint = (p: number) => 1 - Math.pow(1 - clamp(p), 5);
export const easeInCubic = (p: number) => Math.pow(clamp(p), 3);
export const easeInQuart = (p: number) => Math.pow(clamp(p), 4);
/** damped settle 0 -> 1 with one small overshoot */
export const settle = (p: number) => {
	const x = clamp(p);
	return 1 - Math.exp(-6.5 * x) * Math.cos(9 * x);
};

export const lerpRect = (a: Rect, b: Rect, t: number): Rect => ({
	x: lerp(a.x, b.x, t),
	y: lerp(a.y, b.y, t),
	w: lerp(a.w, b.w, t),
	h: lerp(a.h, b.h, t),
});

/**
 * Widen a crop about its centre by k (0.03 = 3 % wider), clamped inside the source. A wider crop
 * CONTAINS the crop `introkit frame` verified, so the face and its head / chin / side margins stay
 * in frame: every camera move in this kit zooms OUT from the verified framing, never in.
 */
export const widenRect = (r: Rect, k: number, srcW: number, srcH: number): Rect => {
	if (k <= 0) return r;
	let w = r.w * (1 + k);
	let h = r.h * (1 + k);
	const cap = Math.min(srcW / w, srcH / h, 1);
	w *= cap;
	h *= cap;
	if (w < r.w || h < r.h) return r;
	const x = clamp(r.x + r.w / 2 - w / 2, 0, srcW - w);
	const y = clamp(r.y + r.h / 2 - h / 2, 0, srcH - h);
	return {x, y, w, h};
};

export const axes = (wght: number | null, wdth: number | null) =>
	wght == null ? undefined : `'wght' ${wght.toFixed(1)}, 'wdth' ${(wdth ?? 100).toFixed(1)}`;

export const hash = (n: number) => {
	const s = Math.sin(n * 127.1 + 311.7) * 43758.5453;
	return s - Math.floor(s);
};
