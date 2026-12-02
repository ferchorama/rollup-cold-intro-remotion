import React from 'react';
import {AbsoluteFill, useVideoConfig} from 'remotion';
import {clamp, easeInQuart, easeOutExpo} from './util';

/** Uneven strip heights (deterministic) read as a cut, not a blind. */
export const stripEdges = (n: number, seed: number, H: number) => {
	const w = Array.from({length: n}, (_, k) => 0.55 + Math.abs(Math.sin((k + 1) * 12.9898 + seed * 78.233)) * 0.9);
	const sum = w.reduce((a, b) => a + b, 0);
	const edges = [0];
	for (const v of w) edges.push(edges[edges.length - 1] + (v / sum) * H);
	return edges;
};

/** Offset (px) of strip k when slicing OUT, f frames into an n-frame exit. */
export const sliceOut = (f: number, k: number, n: number, dir: number, W = 1920) => {
	const p = easeInQuart(clamp((f - k * 0.3) / Math.max(1, n - 1)));
	return {x: (k % 2 === 0 ? 1 : -1) * dir * p * 1.2 * W, p};
};

/** Offset of strip k when slicing IN, landing exactly at f = n. */
export const sliceIn = (f: number, k: number, n: number, dir: number, W = 1920) => {
	const p = easeOutExpo(clamp((f - k * 0.35) / Math.max(1, n - 2.8)));
	return {x: (k % 2 === 0 ? -1 : 1) * dir * (1 - p) * 1.2 * W, p: 1 - p};
};

export const Slices: React.FC<{
	n: number;
	seed: number;
	offset: (k: number) => {x: number; p: number};
	edge: string;
	children: React.ReactNode;
}> = ({n, seed, offset, edge, children}) => {
	const {height: H} = useVideoConfig();
	const e = stripEdges(n, seed, H);
	return (
		<AbsoluteFill style={{backgroundColor: '#000', overflow: 'hidden'}}>
			{Array.from({length: n}).map((_, k) => {
				const {x, p} = offset(k);
				const motion = clamp(Math.abs(p) * 1.6);
				return (
					<AbsoluteFill
						key={k}
						style={{
							clipPath: `inset(${e[k].toFixed(1)}px 0 ${(H - e[k + 1]).toFixed(1)}px 0)`,
							transform: `translateX(${x.toFixed(1)}px)`,
							filter: motion > 0.02 ? `blur(${(motion * 7).toFixed(2)}px) brightness(${(1 + motion * 0.35).toFixed(3)})` : undefined,
						}}
					>
						{children}
						{/* hot leading edge on each moving strip */}
						{motion > 0.02 ? (
							<div
								style={{
									position: 'absolute',
									left: 0,
									right: 0,
									top: e[k],
									height: 3,
									background: edge,
									opacity: motion * 0.9,
									boxShadow: `0 0 16px ${edge}`,
								}}
							/>
						) : null}
					</AbsoluteFill>
				);
			})}
		</AbsoluteFill>
	);
};
