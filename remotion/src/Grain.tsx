import React from 'react';
import {AbsoluteFill} from 'remotion';

// Fine animated film grain: texture only, no tint (design system: no colour grade).
export const Grain: React.FC<{frame: number; amount: number}> = ({frame, amount}) => {
	const seed = frame % 12;
	return (
		<AbsoluteFill style={{pointerEvents: 'none', mixBlendMode: 'overlay', opacity: amount * 4}}>
			<svg width="1920" height="1080">
				<filter id={`g${seed}`} x="0" y="0" width="100%" height="100%">
					<feTurbulence type="fractalNoise" baseFrequency="0.85" numOctaves="2" seed={seed + 1} stitchTiles="stitch" />
					<feColorMatrix type="saturate" values="0" />
				</filter>
				<rect width="1920" height="1080" filter={`url(#g${seed})`} />
			</svg>
		</AbsoluteFill>
	);
};
