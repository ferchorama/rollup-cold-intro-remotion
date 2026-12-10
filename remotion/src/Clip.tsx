import React from 'react';
import {AbsoluteFill, Freeze, Img, OffthreadVideo, staticFile, useCurrentFrame, useVideoConfig} from 'remotion';
import type {ClipShot, IntroProps, Rect} from './types';
import {clamp, easeInOutCos, easeOutExpo, easeOutQuint, keyColour, lerpRect, widenRect} from './util';
import {Captions, highlightOnsets} from './Captions';
import {Tag} from './Tag';

export const Plate: React.FC<{shot: ClipShot; rect: Rect; filter?: string}> = ({shot, rect, filter}) => {
	const {width: W, height: H} = useVideoConfig();
	const sx = W / rect.w;
	const sy = H / rect.h;
	return (
		<AbsoluteFill style={{overflow: 'hidden'}}>
			<OffthreadVideo
				src={staticFile(shot.video)}
				muted
				style={{
					position: 'absolute',
					left: 0,
					top: 0,
					width: shot.srcW * sx,
					height: shot.srcH * sy,
					maxWidth: 'none',
					transformOrigin: '0 0',
					transform: `translate(${-rect.x * sx}px, ${-rect.y * sy}px)`,
					filter,
				}}
			/>
		</AbsoluteFill>
	);
};

/** Placed plate (operator, 2026-12-09, Illia NEAR): the widest CLEAN region of a close-up broadcast source (no bugs,
 * no chyron) at its minimum zoom, put where the face sits on one third; the uncovered side of the 16:9 frame is a
 * blurred, dimmed copy of the same region with a feathered seam, and the captions sit over it. */
export const PlacedPlate: React.FC<{shot: ClipShot}> = ({shot}) => {
	const {width: W, height: H} = useVideoConfig();
	const r = shot.rect0;
	const pl = shot.place!;
	const z = H / r.h;
	const pw = r.w * z;
	const fe = pl.feather;
	const mask =
		pl.fill === 'left'
			? `linear-gradient(to right, rgba(0,0,0,0) 0px, #000 ${fe}px)`
			: pl.fill === 'right'
				? `linear-gradient(to left, rgba(0,0,0,0) 0px, #000 ${fe}px)`
				: 'none';
	return (
		<AbsoluteFill style={{overflow: 'hidden', backgroundColor: '#000'}}>
			<Plate shot={shot} rect={r} filter={`blur(${pl.blur}px) brightness(${pl.dim}) saturate(1.1)`} />
			<div
				style={{
					position: 'absolute',
					left: pl.x,
					top: 0,
					width: pw,
					height: H,
					overflow: 'hidden',
					WebkitMaskImage: mask,
					maskImage: mask,
				}}
			>
				<OffthreadVideo
					src={staticFile(shot.video)}
					muted
					style={{
						position: 'absolute',
						left: 0,
						top: 0,
						width: shot.srcW * z,
						height: shot.srcH * z,
						maxWidth: 'none',
						transformOrigin: '0 0',
						transform: `translate(${-r.x * z}px, ${-r.y * z}px)`,
					}}
				/>
			</div>
		</AbsoluteFill>
	);
};

/** Crop rect on local frame f: verified start -> push end, plus zoom-OUT-only impact moves. */
export const plateRect = (shot: ClipShot, f: number, props: IntroProps, entry = true) => {
	const p = shot.frames > 1 ? f / (shot.frames - 1) : 0;
	const base = shot.rect1 ? lerpRect(shot.rect0, shot.rect1, shot.ease === 'linear' ? p : easeInOutCos(p)) : shot.rect0;
	if (shot.hasMatte) return base; // a matte hides a 2nd person: never widen past it
	let kick = 0;
	if (!props.steady) for (const g of highlightOnsets(shot, props.fps)) {
		const d = f - g;
		if (d >= 0 && d < 16) kick = Math.max(kick, 0.03 * Math.sin(Math.PI * (d / 16)) * Math.exp(-d / 7));
	}
	const settleIn = entry && !shot.plainCut ? 0.055 * (1 - easeOutQuint(f / 14)) : 0;
	const onset = props.steady ? 0 : props.onset[shot.from + f] ?? 0;
	return widenRect(base, props.intensity * (settleIn + kick + 0.007 * onset), shot.srcW, shot.srcH);
};

/** Everything a clip draws at local frame f (used live, and frozen inside the slice cuts). */
export const ClipBody: React.FC<{shot: ClipShot; props: IntroProps; f: number; captions?: boolean}> = ({
	shot,
	props,
	f,
	captions = true,
}) => {
	const {width: W, height: H} = props;
	const t = f / props.fps;
	const rect = plateRect(shot, f, props);
	const scrimOpacity = shot.plainCut ? 1 : clamp((t - shot.firstWord + 0.1) / 0.4);
	// a single soft light pass across the plate as the shot opens
	const sweep = shot.plainCut || props.noSweep ? 1 : clamp(f / 16);
	return (
		<AbsoluteFill style={{backgroundColor: '#000'}}>
			{/* Freeze pins the source frame to f, so a frozen ClipBody inside a Cut shows the right picture */}
			<Freeze frame={f}>
				{shot.place ? <PlacedPlate shot={shot} /> : <Plate shot={shot} rect={rect} />}
			</Freeze>
			{shot.maskBelow != null ? (
				// the source has a burned-in lower third + ticker from `maskBelow` (source y) down: fade the plate to
				// black over the 30 source px above it, solid black below
				<div
					style={{
						position: 'absolute',
						left: 0,
						right: 0,
						bottom: 0,
						top: ((shot.maskBelow - 30 - rect.y) * H) / rect.h,
						background: `linear-gradient(to bottom, rgba(0,0,0,0), #000 ${(30 * H) / rect.h}px)`,
					}}
				/>
			) : null}
			{sweep < 1 ? (
				<AbsoluteFill
					style={{
						mixBlendMode: 'screen',
						opacity: 0.28 * props.intensity * Math.sin(Math.PI * sweep),
						background: `linear-gradient(112deg, rgba(255,255,255,0) ${-40 + sweep * 150}%, rgba(255,236,205,0.85) ${-22 + sweep * 150}%, rgba(255,255,255,0) ${-4 + sweep * 150}%)`,
					}}
				/>
			) : null}
			{shot.matte && shot.matteMode === 'defocus' && shot.matteLayers && shot.matteLayers.length
				? shot.matteLayers.map((L, k) => (
						// progressive defocus: each layer blurrier + darker, fading in over its own band of the ramp, so the
						// blur grows with distance (depth of field) and no pixel mixes a sharp and a fully blurred picture
						<AbsoluteFill
							key={k}
							style={{
								WebkitMaskImage: `url(${staticFile(L.mask)})`,
								maskImage: `url(${staticFile(L.mask)})`,
								WebkitMaskSize: `${W}px ${H}px`,
								maskSize: `${W}px ${H}px`,
							}}
						>
							<Freeze frame={f}>
								<Plate shot={shot} rect={rect} filter={`blur(${L.blur}px) brightness(${L.dim}) saturate(1.1)`} />
							</Freeze>
						</AbsoluteFill>
					))
				: null}
			{shot.matte && shot.matteMode === 'defocus' && !(shot.matteLayers && shot.matteLayers.length) ? (
				// defocus matte: the soft matte png is the ALPHA MASK of a blurred + dimmed copy of the plate. The
				// neighbour becomes an unreadable out-of-focus shape and the room light carries across the frame,
				// instead of half the screen going black (operator, 2026-12-07). Drawn under the scrim (text legibility).
				<AbsoluteFill
					style={{
						WebkitMaskImage: `url(${staticFile(shot.matte)})`,
						maskImage: `url(${staticFile(shot.matte)})`,
						WebkitMaskSize: `${W}px ${H}px`,
						maskSize: `${W}px ${H}px`,
					}}
				>
					<Freeze frame={f}>
						<Plate shot={shot} rect={rect} filter={`blur(${shot.matteBlur ?? 46}px) brightness(${shot.matteDim ?? 0.42}) saturate(1.15)`} />
					</Freeze>
				</AbsoluteFill>
			) : null}
			{shot.scrim ? (
				<Img src={staticFile(shot.scrim)} style={{position: 'absolute', inset: 0, width: W, height: H, opacity: scrimOpacity}} />
			) : null}
			{shot.matte && shot.matteMode !== 'defocus' ? (
				<Img src={staticFile(shot.matte)} style={{position: 'absolute', inset: 0, width: W, height: H}} />
			) : null}
			{captions ? (
				<>
					<Tag shot={shot} f={f} fps={props.fps} />
					<Captions shot={shot} frame={f} fps={props.fps} intensity={props.intensity} />
				</>
			) : null}
		</AbsoluteFill>
	);
};

export const Clip: React.FC<{shot: ClipShot; props: IntroProps}> = ({shot, props}) => {
	const f = useCurrentFrame();
	const {width: W, height: H} = props;
	// Shot entry of the very first shot: an 8-frame key-coloured horizontal iris, NOT the 9-strip
	// slice used on the cuts. One unsplit picture on every frame, so the kit's FRAMING gate (YuNet
	// on frames 0, 3, 6 ... of every shot: exactly one face, head/chin margins) still sees one whole
	// face; nine strips flying in would fragment the face on the sampled frames 0, 3 and 6.
	if (shot.index === 0 && f < 8) {
		const o = easeOutExpo((f + 1) / 8);
		const mid = H / 2;
		const half = mid * o;
		const edge = keyColour(0);
		return (
			<AbsoluteFill style={{backgroundColor: '#000'}}>
				<AbsoluteFill style={{clipPath: `inset(${(mid - half).toFixed(1)}px 0 ${(mid - half).toFixed(1)}px 0)`}}>
					<ClipBody shot={shot} props={props} f={f} />
				</AbsoluteFill>
				{[mid - half, mid + half].map((y, j) => (
					<div
						key={j}
						style={{
							position: 'absolute',
							left: 0,
							width: W,
							top: y - 2,
							height: 4,
							background: edge,
							boxShadow: `0 0 28px ${edge}, 0 0 6px #fff`,
							opacity: 1 - o * 0.85,
						}}
					/>
				))}
			</AbsoluteFill>
		);
	}
	return <ClipBody shot={shot} props={props} f={f} />;
};
