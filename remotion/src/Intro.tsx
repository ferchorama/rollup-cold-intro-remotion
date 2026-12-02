import React, {useEffect, useState} from 'react';
import {AbsoluteFill, continueRender, delayRender, Sequence, staticFile, useCurrentFrame} from 'remotion';
import type {ClipShot, IntroProps} from './types';
import {Clip} from './Clip';
import {Cut} from './Cut';
import {TitleCard} from './TitleCard';
import {EndCard} from './EndCard';
import {Grain} from './Grain';
import {CLAIM_FAMILY, MONO_FAMILY, SERIF_FAMILY} from './util';

const useFonts = (fonts: IntroProps['fonts']) => {
	const [handle] = useState(() => delayRender('fonts'));
	useEffect(() => {
		const list: [string, string, FontFaceDescriptors][] = [
			[CLAIM_FAMILY, fonts.claim, {weight: '100 900', stretch: '62% 125%'}],
			[SERIF_FAMILY, fonts.serif, {style: 'italic'}],
			[MONO_FAMILY, fonts.mono, {weight: '100 800'}],
		];
		Promise.all(
			list.map(async ([family, file, desc]) => {
				const ff = new FontFace(family, `url(${staticFile(file)})`, desc);
				await ff.load();
				(document.fonts as unknown as {add: (f: FontFace) => void}).add(ff);
			}),
		)
			.then(() => continueRender(handle))
			.catch((err) => {
				console.error(err);
				continueRender(handle);
			});
	}, [fonts, handle]);
};

export const Intro: React.FC<IntroProps> = (props) => {
	useFonts(props.fonts);
	const frame = useCurrentFrame();
	const clips = new Map<number, ClipShot>();
	for (const s of props.shots) if (s.kind === 'clip') clips.set(s.i, s);
	return (
		<AbsoluteFill style={{backgroundColor: '#000'}}>
			{props.shots.map((s) => (
				<Sequence key={s.i} from={s.from} durationInFrames={s.frames} layout="none">
					{s.kind === 'clip' ? (
						<Clip shot={s} props={props} />
					) : s.kind === 'black' ? (
						<Cut shot={s} props={props} clips={clips} />
					) : s.kind === 'card' ? (
						<TitleCard shot={s} props={props} clips={clips} />
					) : (
						<EndCard shot={s} props={props} />
					)}
				</Sequence>
			))}
			{props.grain > 0 ? <Grain frame={frame} amount={props.grain} /> : null}
		</AbsoluteFill>
	);
};
