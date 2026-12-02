import React from 'react';
import {AbsoluteFill, Img, staticFile, useCurrentFrame} from 'remotion';
import type {EndShot, IntroProps} from './types';
import {ACCENT, clamp, easeInOutCos, easeOutExpo, MONO_FAMILY} from './util';

/** Optional end card (`end_card: true`): logo forged out of light, then the gold tagline. */
export const EndCard: React.FC<{shot: EndShot; props: IntroProps}> = ({shot, props}) => {
	const f = useCurrentFrame();
	const t = f / props.fps;
	const g = shot.from + f;
	const beat = props.beat[g] ?? 0;
	const push = 1 + 0.03 * easeInOutCos(f / Math.max(1, shot.frames - 1));
	const w = shot.logoW;
	const h = (shot.logoH * w) / Math.max(1, shot.logoW);
	const x = (props.width - w) / 2;
	const y = Math.round(props.height * 0.324); // 350 px at 1080
	const reveal = easeOutExpo(t / 0.5);
	const sweep = clamp((t - 0.35) / 0.7);
	const logoUrl = staticFile(shot.logo);
	return (
		<AbsoluteFill style={{background: 'linear-gradient(180deg, #06080E 0%, #0B0F1A 100%)'}}>
			<AbsoluteFill
				style={{
					background: `radial-gradient(ellipse 50% 45% at 50% 42%, rgba(96,72,20,${(0.5 + 0.3 * beat).toFixed(3)}) 0%, rgba(0,0,0,0) 72%)`,
				}}
			/>
			<AbsoluteFill style={{transform: `scale(${push})`}}>
				<Img
					src={logoUrl}
					style={{
						position: 'absolute',
						left: x,
						top: y,
						width: w,
						height: h,
						opacity: reveal,
						filter: `blur(${((1 - reveal) * 14).toFixed(2)}px) brightness(${(1 + (1 - reveal) * 1.5).toFixed(3)})`,
						transform: `scale(${1.12 - 0.12 * reveal})`,
					}}
				/>
				{sweep > 0 && sweep < 1 ? (
					<div
						style={{
							position: 'absolute',
							left: x,
							top: y,
							width: w,
							height: h,
							WebkitMaskImage: `url(${logoUrl})`,
							WebkitMaskSize: '100% 100%',
							background: `linear-gradient(105deg, rgba(255,255,255,0) ${-30 + sweep * 140}%, rgba(255,240,200,0.95) ${-15 + sweep * 140}%, rgba(255,255,255,0) ${sweep * 140}%)`,
							mixBlendMode: 'screen',
						}}
					/>
				) : null}
				{(() => {
					const q = easeOutExpo((t - 0.3) / 0.6);
					if (q <= 0) return null;
					return (
						<div
							style={{
								position: 'absolute',
								left: 0,
								width: props.width,
								top: y + h + 70,
								textAlign: 'center',
								fontFamily: MONO_FAMILY,
								fontSize: 40,
								color: ACCENT,
								letterSpacing: `${0.1 + (1 - q) * 0.6}em`,
								opacity: q,
							}}
						>
							{shot.tagline}
						</div>
					);
				})()}
			</AbsoluteFill>
		</AbsoluteFill>
	);
};
