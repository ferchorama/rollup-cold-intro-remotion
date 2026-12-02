import React from 'react';
import {AbsoluteFill, useCurrentFrame} from 'remotion';
import type {CardShot, ClipShot, IntroProps} from './types';
import {ClipBody} from './Clip';
import {ACCENT, axes, clamp, CLAIM_FAMILY, easeInOutCos, easeOutExpo, MONO_FAMILY, settle} from './util';

/**
 * Title card over LIVE guest footage (the first guest clip, its verified framing, darkened), with
 * the name morphing from hairline to expanded black on the text side and the title typed in mono.
 */
export const TitleCard: React.FC<{shot: CardShot; props: IntroProps; clips: Map<number, ClipShot>}> = ({shot, props, clips}) => {
	const f = useCurrentFrame();
	const t = f / props.fps;
	const I = props.intensity;
	const plate = shot.plate != null ? clips.get(shot.plate) : undefined;
	const push = 1 + 0.045 * easeInOutCos(f / Math.max(1, shot.frames - 1));
	const right = shot.side === 'right';
	const S = shot.nameSize;
	const lineH = S * 0.96;
	const blockH = shot.name.length * lineH;
	const top0 = props.height / 2 - blockH / 2 - 30;
	const typed = Math.max(0, Math.floor((f - 16) * 1.5));
	const rule = easeOutExpo((t - 0.3) / 0.5);
	return (
		<AbsoluteFill style={{backgroundColor: '#000', overflow: 'hidden'}}>
			<AbsoluteFill style={{transform: `scale(${push})`}}>
				{plate ? (
					<AbsoluteFill style={{filter: 'brightness(0.55) contrast(1.08)'}}>
						<ClipBody shot={plate} props={props} f={Math.min(plate.frames - 1, f)} captions={false} />
					</AbsoluteFill>
				) : null}
				<AbsoluteFill
					style={{
						background: right
							? 'linear-gradient(90deg, rgba(0,0,0,0) 30%, rgba(0,0,0,0.82) 62%, rgba(0,0,0,0.92) 100%)'
							: 'linear-gradient(270deg, rgba(0,0,0,0) 30%, rgba(0,0,0,0.82) 62%, rgba(0,0,0,0.92) 100%)',
					}}
				/>
			</AbsoluteFill>
			{/* accent rule */}
			<div
				style={{
					position: 'absolute',
					top: top0 - 34,
					[right ? 'right' : 'left']: 96,
					width: 220 * rule,
					height: 8,
					background: ACCENT,
					boxShadow: `0 0 24px ${ACCENT}`,
				}}
			/>
			{shot.name.map((line, j) => (
				<div
					key={j}
					style={{
						position: 'absolute',
						top: top0 + j * lineH,
						[right ? 'right' : 'left']: 96,
						height: lineH,
						lineHeight: `${lineH}px`,
						fontFamily: CLAIM_FAMILY,
						fontSize: S,
						color: '#fff',
						whiteSpace: 'pre',
						textShadow: '0 12px 40px rgba(0,0,0,0.6)',
					}}
				>
					{Array.from(line).map((ch, k) => {
						const lt = t - 0.08 - j * 0.14 - k * 0.028;
						const p = easeOutExpo(lt / 0.36);
						const wd = shot.nameWdth[j] ?? 110;
						return (
							<span
								key={k}
								style={{
									display: 'inline-block',
									whiteSpace: 'pre',
									fontVariationSettings: axes(120 + 780 * p, Math.max(62, wd - 50) + 50 * p),
									opacity: clamp(lt / 0.05),
									transform: `translateY(${((1 - settle(lt / 0.42)) * 0.4 * S * I).toFixed(2)}px)`,
									filter: p < 0.98 ? `blur(${((1 - p) * 8).toFixed(2)}px)` : undefined,
								}}
							>
								{ch}
							</span>
						);
					})}
				</div>
			))}
			<div
				style={{
					position: 'absolute',
					top: top0 + blockH + 30,
					[right ? 'right' : 'left']: 100,
					fontFamily: MONO_FAMILY,
					fontVariationSettings: "'wght' 600",
					fontSize: 34,
					letterSpacing: '0.2em',
					color: ACCENT,
					whiteSpace: 'pre',
				}}
			>
				{shot.title.slice(0, typed)}
				{typed < shot.title.length + 8 && Math.floor(f / 4) % 2 === 0 ? <span>▍</span> : null}
			</div>
			{shot.venue ? (
				<div
					style={{
						position: 'absolute',
						bottom: 80,
						[right ? 'right' : 'left']: 100,
						fontFamily: MONO_FAMILY,
						fontSize: 22,
						letterSpacing: '0.24em',
						color: 'rgba(255,255,255,0.6)',
						opacity: clamp((t - 0.9) / 0.4),
					}}
				>
					{shot.venue}
				</div>
			) : null}
		</AbsoluteFill>
	);
};
