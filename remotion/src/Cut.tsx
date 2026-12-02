import React from 'react';
import {AbsoluteFill, useCurrentFrame} from 'remotion';
import type {BlackShot, ClipShot, IntroProps} from './types';
import {ClipBody} from './Clip';
import {Slices, sliceIn, sliceOut} from './Slices';
import {keyColour} from './util';

/**
 * The gap between beats (the kit's 10-frame black, where no one speaks). Instead of a dip, the
 * outgoing shot is sliced into strips that fire off-screen in alternating directions, and the
 * incoming shot's first frame slices in to land exactly on the cut. The final black tail only
 * slices out, then holds clean black for the music fade.
 */
export const Cut: React.FC<{shot: BlackShot; props: IntroProps; clips: Map<number, ClipShot>}> = ({shot, props, clips}) => {
	const f = useCurrentFrame();
	const prev = shot.prev != null ? clips.get(shot.prev) : undefined;
	const next = shot.next != null ? clips.get(shot.next) : undefined;
	const outN = shot.final ? 8 : Math.max(4, Math.round(shot.frames * 0.55));
	const inStart = Math.max(2, Math.round(shot.frames * 0.3));
	const dir = shot.index % 2 === 0 ? 1 : -1;
	const n = 9;
	const seed = shot.index + 1;
	return (
		<AbsoluteFill style={{backgroundColor: '#000'}}>
			{prev && f < outN ? (
				<Slices n={n} seed={seed} offset={(k) => sliceOut(f, k, outN, dir, props.width)} edge={keyColour(prev.index)}>
					<ClipBody shot={prev} props={props} f={prev.frames - 1} />
				</Slices>
			) : null}
			{next && !shot.final && f >= inStart ? (
				<Slices n={n} seed={seed + 7} offset={(k) => sliceIn(f - inStart, k, shot.frames - inStart, -dir, props.width)} edge={keyColour(next.index)}>
					<ClipBody shot={next} props={props} f={0} />
				</Slices>
			) : null}
		</AbsoluteFill>
	);
};
