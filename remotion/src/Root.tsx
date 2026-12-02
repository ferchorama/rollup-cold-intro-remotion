import React from 'react';
import {Composition} from 'remotion';
import {Intro} from './Intro';
import type {IntroProps} from './types';

// Placeholder so `remotion studio` opens without props; real renders always pass --props.
const empty: IntroProps = {
	name: 'preview',
	fps: 30,
	width: 1920,
	height: 1080,
	durationInFrames: 30,
	shots: [{kind: 'black', i: 1, from: 0, frames: 30, index: 0, final: true, prev: null, next: null}],
	beat: [],
	onset: [],
	fonts: {claim: 'fonts/Archivo[wdth,wght].ttf', serif: 'fonts/InstrumentSerif-Italic.ttf', mono: 'fonts/JetBrainsMono[wght].ttf'},
	grain: 0.04,
	intensity: 1,
};

export const Root: React.FC = () => (
	<Composition
		id="ColdOpen"
		component={Intro as unknown as React.FC<Record<string, unknown>>}
		defaultProps={empty as unknown as Record<string, unknown>}
		durationInFrames={30}
		fps={30}
		width={1920}
		height={1080}
		calculateMetadata={({props}) => {
			const p = props as unknown as IntroProps;
			return {durationInFrames: p.durationInFrames, fps: p.fps, width: p.width, height: p.height};
		}}
	/>
);
