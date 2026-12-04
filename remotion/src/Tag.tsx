import React from 'react';
import type {ClipShot} from './types';
import {clamp, easeOutExpo, keyColour, MONO_FAMILY} from './util';

/** Mono speaker tag, typed on at the top of the text side (never over the face). */
export const Tag: React.FC<{shot: ClipShot; f: number; fps: number}> = ({shot, f: local, fps}) => {
	// --hold-tags: count from the start of this speaker's run of jump-cut pieces, fade only at the run's end
	const f = local + (shot.tagFrom ?? 0);
	const total = shot.tagTotal ?? shot.frames;
	const name = shot.tag?.name;
	if (!name) return null;
	const ACCENT = keyColour(shot.tagIndex ?? shot.index);
	const role = shot.tag.role || '';
	const start = 5;
	const k = (f - start) * 1.6; // characters typed so far
	if (k <= 0) return null;
	const nameN = Math.min(name.length, Math.floor(k));
	const roleN = Math.max(0, Math.min(role.length, Math.floor(k - name.length * 0.6)));
	const done = nameN >= name.length && roleN >= role.length;
	const doneAt = start + (Math.max(name.length, name.length * 0.6 + role.length) + 1) / 1.6;
	const cursorOn = !done || (f - doneAt < 12 && Math.floor(f / 4) % 2 === 0);
	const right = shot.side === 'right';
	const bar = easeOutExpo((f - start) / 14);
	const fade = 1 - clamp((f - (total - 6)) / 6);
	const align: React.CSSProperties = right ? {right: 96, textAlign: 'right'} : {left: 96, textAlign: 'left'};
	return (
		<div style={{position: 'absolute', top: 92, ...align, opacity: fade, fontFamily: MONO_FAMILY}}>
			<div style={{display: 'flex', flexDirection: right ? 'row-reverse' : 'row', alignItems: 'center', gap: 14}}>
				<div style={{width: 14, height: 14, background: ACCENT, transform: `scale(${bar})`, boxShadow: `0 0 12px ${ACCENT}`}} />
				<div
					style={{
						fontSize: 30,
						fontVariationSettings: "'wght' 760",
						letterSpacing: '0.18em',
						color: '#fff',
						whiteSpace: 'pre',
						textShadow: '0 2px 10px rgba(0,0,0,0.6)',
					}}
				>
					{name.slice(0, nameN)}
					{cursorOn && nameN < name.length + 1 && roleN === 0 ? <span style={{color: ACCENT}}>▍</span> : null}
				</div>
			</div>
			{role ? (
				<div
					style={{
						marginTop: 8,
						[right ? 'marginRight' : 'marginLeft']: 28,
						fontSize: 21,
						fontVariationSettings: "'wght' 420",
						letterSpacing: '0.22em',
						color: 'rgba(255,255,255,0.68)',
						whiteSpace: 'pre',
					}}
				>
					{role.slice(0, roleN)}
					{cursorOn && roleN > 0 ? <span style={{color: ACCENT}}>▍</span> : null}
				</div>
			) : null}
			<div
				style={{
					marginTop: 14,
					height: 1,
					width: 180 * bar,
					background: 'linear-gradient(90deg, rgba(255,255,255,0.7), rgba(255,255,255,0))',
					transform: right ? 'scaleX(-1)' : undefined,
					marginLeft: right ? 'auto' : undefined,
				}}
			/>
		</div>
	);
};
