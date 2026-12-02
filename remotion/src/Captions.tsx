import React from 'react';
import {AbsoluteFill} from 'remotion';
import type {ClipShot, Word} from './types';
import {axes, keyColour, partnerColour, tint, clamp, CLAIM_FAMILY, easeOutCubic, easeOutExpo, INK, SERIF_FAMILY, settle} from './util';

export const highlightOnsets = (shot: ClipShot, fps: number) =>
	shot.words.filter((w) => w.gold).map((w) => Math.round(w.t * fps));

/** Page shown at time t (kit rule: a page appears 40 ms before its first word). */
const activePage = (shot: ClipShot, t: number) => {
	let act = shot.pages[0]?.page ?? 0;
	let since = -1e9;
	for (const p of shot.pages) {
		if (p.page === shot.pages[0].page || t >= p.start - 0.04) {
			act = p.page;
			since = p.start - 0.04;
		}
	}
	return {act, since};
};

const SHADOW = '0 6px 22px rgba(0,0,0,0.55), 0 1px 2px rgba(0,0,0,0.5)';

type WP = {w: Word; dt: number; side: 'left' | 'right'; exit: number; I: number; order: number; hue: string; accent: string};

const box = (w: Word, extra: React.CSSProperties = {}): React.CSSProperties => ({
	position: 'absolute',
	left: w.x,
	top: w.top,
	height: w.lh,
	lineHeight: `${w.lh}px`,
	fontSize: w.size,
	whiteSpace: 'pre',
	...extra,
});

const exitStyle = (exit: number, order: number, size: number) => {
	const e = easeOutCubic(clamp(exit * 1.25 - order * 0.05));
	return {
		transform: `translateY(${(-0.22 * size * e).toFixed(2)}px)`,
		opacity: 1 - e,
		blur: 10 * e,
	};
};

/** CLAIM: the word is born thin and narrow and swells into expanded black as it rises into place. */
const Claim: React.FC<WP> = ({w, dt, side, exit, I, order, hue}) => {
	const p = easeOutExpo(dt / 0.28);
	const wght = 160 + (900 - 160) * p;
	const wd0 = Math.max(62, (w.wdth ?? 125) - 45);
	const wdth = wd0 + ((w.wdth ?? 125) - wd0) * p; // always <= final width: ink never reaches past its slot
	const rise = (1 - settle(dt / 0.34)) * 0.32 * w.size * I;
	const ex = exitStyle(exit, order, w.size);
	const inner = side === 'left' ? '100%' : '0%';
	const ghost = clamp(1 - dt / 0.32);
	const bl = 6 * Math.pow(clamp(1 - dt / 0.12), 2) * I + ex.blur;
	return (
		<>
			{/* outline shock: an echo of the word that blasts outward (away from the face) and dies */}
			{ghost > 0 && exit === 0 ? (
				<div
					style={box(w, {
						fontFamily: CLAIM_FAMILY,
						fontVariationSettings: axes(900, w.wdth),
						color: 'transparent',
						WebkitTextStroke: `3px ${hue}`,
						transformOrigin: `${inner} 55%`,
						transform: `scale(${1 + (1 - ghost) * 0.55 * I})`,
						opacity: 0.55 * ghost * clamp(dt / 0.03),
					})}
				>
					{w.text}
				</div>
			) : null}
			<div
				style={box(w, {
					fontFamily: CLAIM_FAMILY,
					fontVariationSettings: axes(wght, wdth),
					color: '#fff',
					textShadow: `${(0.035 * w.size * p).toFixed(1)}px ${(0.035 * w.size * p).toFixed(1)}px 0 ${hue}, ${SHADOW}`,
					transform: `translateY(${rise.toFixed(2)}px) ${ex.transform}`,
					opacity: clamp(dt / 0.035) * ex.opacity,
					filter: bl > 0.05 ? `blur(${bl.toFixed(2)}px)` : undefined,
				})}
			>
				{w.text}
			</div>
		</>
	);
};

/** HIGHLIGHT: same birth, then a solid accent bar slams across behind it and the word knocks out to ink. */
const Highlight: React.FC<WP> = ({w, dt, side, exit, I, order, accent}) => {
	const p = easeOutExpo(dt / 0.26);
	const wght = 160 + (900 - 160) * p;
	const wd0 = Math.max(62, (w.wdth ?? 125) - 45);
	const wdth = wd0 + ((w.wdth ?? 125) - wd0) * p;
	const rise = (1 - settle(dt / 0.34)) * 0.32 * w.size * I;
	const ex = exitStyle(exit, order, w.size);
	// bar geometry from the solved ink box (padding stays inside the maxw gap)
	const padX = 0.11 * w.size;
	const padY = 0.09 * w.size;
	const bx0 = w.ink[0] - padX;
	const bx1 = w.ink[2] + padX;
	const by0 = w.ink[1] - padY;
	const by1 = w.ink[3] + padY;
	const bp = easeOutExpo((dt - 0.05) / 0.22);
	const fromLeft = side === 'left';
	const cur0 = fromLeft ? bx0 : bx1 - (bx1 - bx0) * bp;
	const cur1 = fromLeft ? bx0 + (bx1 - bx0) * bp : bx1;
	const sheen = clamp((dt - 0.34) / 0.5);
	const textStyle = (color: string): React.CSSProperties =>
		box(w, {
			fontFamily: CLAIM_FAMILY,
			fontVariationSettings: axes(wght, wdth),
			color,
			transform: `translateY(${rise.toFixed(2)}px)`,
		});
	return (
		<div
			style={{
				position: 'absolute',
				inset: 0,
				transform: ex.transform,
				opacity: clamp(dt / 0.035) * ex.opacity,
				filter: ex.blur > 0.05 ? `blur(${ex.blur.toFixed(2)}px)` : undefined,
			}}
		>
			{bp > 0 ? (
				<div
					style={{
						position: 'absolute',
						left: cur0,
						top: by0,
						width: Math.max(0, cur1 - cur0),
						height: by1 - by0,
						background: accent,
						boxShadow: `0 10px 40px rgba(0,0,0,0.45), 0 0 ${(40 * (1 - bp) + 8).toFixed(1)}px ${accent}`,
						overflow: 'hidden',
					}}
				>
					{sheen > 0 && sheen < 1 ? (
						<div
							style={{
								position: 'absolute',
								inset: 0,
								background: `linear-gradient(100deg, rgba(255,255,255,0) ${-30 + sheen * 140}%, rgba(255,255,255,0.55) ${-15 + sheen * 140}%, rgba(255,255,255,0) ${sheen * 140}%)`,
							}}
						/>
					) : null}
				</div>
			) : null}
			<div style={{...textStyle('#fff'), textShadow: bp < 1 ? SHADOW : undefined}}>{w.text}</div>
			{bp > 0 ? (
				<div
					style={{
						position: 'absolute',
						left: cur0,
						top: by0,
						width: Math.max(0, cur1 - cur0),
						height: by1 - by0,
						overflow: 'hidden',
					}}
				>
					<div
						style={{
							...textStyle(INK),
							left: w.x - cur0,
							top: w.top - by0,
						}}
					>
						{w.text}
					</div>
				</div>
			) : null}
		</div>
	);
};

/** VOICE: italic serif written on a letter at a time out of a soft focus. */
const Voice: React.FC<WP> = ({w, dt, exit, order, hue}) => {
	const ex = exitStyle(exit, order, w.size);
	return (
		<div
			style={box(w, {
				fontFamily: SERIF_FAMILY,
				fontStyle: 'italic',
				color: tint(hue, 0.28),
				textShadow: SHADOW,
				transform: ex.transform,
				opacity: ex.opacity,
				filter: ex.blur > 0.05 ? `blur(${ex.blur.toFixed(2)}px)` : undefined,
			})}
		>
			{Array.from(w.text).map((ch, k) => {
				const lt = dt - k * 0.016;
				const e = easeOutCubic(lt / 0.3);
				return (
					<span
						key={k}
						style={{
							display: 'inline-block',
							whiteSpace: 'pre',
							opacity: clamp(lt / 0.07),
							transform: `translateY(${((1 - e) * 0.26 * w.size).toFixed(2)}px)`,
							filter: e < 0.98 ? `blur(${((1 - e) * 5).toFixed(2)}px)` : undefined,
						}}
					>
						{ch}
					</span>
				);
			})}
		</div>
	);
};

/** SUPPORT: semibold caps wiped up out of their own baseline. */
const Support: React.FC<WP> = ({w, dt, exit, order, hue}) => {
	const e = easeOutExpo(dt / 0.26);
	const ex = exitStyle(exit, order, w.size);
	return (
		<div
			style={box(w, {
				fontFamily: CLAIM_FAMILY,
				fontVariationSettings: axes(w.wght, w.wdth),
				color: hue,
				textShadow: SHADOW,
				clipPath: `inset(${((1 - e) * 100).toFixed(1)}% -10% -20% -10%)`,
				transform: `translateY(${((1 - e) * 0.35 * w.size).toFixed(2)}px) ${ex.transform}`,
				opacity: clamp(dt / 0.05) * ex.opacity,
				filter: ex.blur > 0.05 ? `blur(${ex.blur.toFixed(2)}px)` : undefined,
			})}
		>
			{w.text}
		</div>
	);
};

const WordView: React.FC<WP> = (p) => {
	if (p.dt < -0.0001) return null;
	if (p.w.kind === 'anton') return p.w.gold ? <Highlight {...p} /> : <Claim {...p} />;
	if (p.w.kind === 'playfair') return <Voice {...p} />;
	return <Support {...p} />;
};

export const Captions: React.FC<{shot: ClipShot; frame: number; fps: number; intensity: number}> = ({
	shot,
	frame,
	fps,
	intensity,
}) => {
	const t = frame / fps;
	const {act, since} = activePage(shot, t);
	const drift = -1.1 * t;
	const exitP = clamp((t - since) / (7 / fps));
	const prevPage = shot.pages.map((p) => p.page).filter((p) => p < act).pop();
	let order = 0;
	const key = keyColour(shot.index);
	const partner = partnerColour(shot.index);
	const accentFor = (w: Word) => (shot.pages.findIndex((p) => p.page === w.page) % 2 === 0 ? key : partner);
	return (
		<AbsoluteFill style={{transform: `translateY(${drift.toFixed(2)}px)`}}>
			{shot.words.map((w) => {
				if (w.page === act) {
					return <WordView key={w.i} w={w} dt={t - w.t} side={shot.side} exit={0} I={intensity} order={0} hue={key} accent={accentFor(w)} />;
				}
				if (prevPage !== undefined && w.page === prevPage && exitP < 1) {
					return <WordView key={w.i} w={w} dt={t - w.t} side={shot.side} exit={exitP} I={intensity} order={order++} hue={key} accent={accentFor(w)} />;
				}
				return null;
			})}
		</AbsoluteFill>
	);
};
