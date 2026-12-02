// Props contract written by scripts/remokit.py `prep`. Caption pen positions are solved in Python
// with PIL on the same font files and variation axes the browser renders, so the ink boxes are the
// ones the layout checked against maxw (and therefore against the face).

export type Rect = {x: number; y: number; w: number; h: number};

export type Word = {
	i: number;
	text: string;
	kind: 'anton' | 'playfair' | 'barlow'; // kit line kinds: claim / voice / support
	size: number;
	wght: number | null;
	wdth: number | null;
	colour: string;
	gold: boolean; // highlight bar
	page: number;
	x: number; // pen x
	top: number; // line box top (baseline - ascent)
	lh: number; // ascent + descent
	asc: number;
	ink: [number, number, number, number];
	t: number; // spoken onset (s from shot start)
	e: number;
};

export type ClipShot = {
	kind: 'clip';
	i: number;
	from: number;
	frames: number;
	beat: string;
	video: string;
	srcW: number;
	srcH: number;
	rect0: Rect;
	rect1: Rect | null;
	ease: 'inout' | 'linear';
	side: 'left' | 'right';
	scrim: string | null;
	matte: string | null;
	hasMatte: boolean;
	firstWord: number;
	words: Word[];
	pages: {page: number; start: number}[];
	textBox: [number, number];
	/** source y from which the plate is faded to black (hides a burned-in lower third / ticker) */
	maskBelow?: number | null;
	index: number;
	last: boolean;
	tag: {name?: string; role?: string};
};

export type BlackShot = {
	kind: 'black';
	i: number;
	from: number;
	frames: number;
	index: number;
	final: boolean;
	prev: number | null; // clip shot id that cuts INTO this gap
	next: number | null; // clip shot id that follows it
};

export type CardShot = {
	kind: 'card';
	i: number;
	from: number;
	frames: number;
	name: string[];
	nameSize: number;
	nameWdth: number[];
	title: string;
	venue: string | null;
	plate: number | null; // guest clip whose footage runs behind the card
	side: 'left' | 'right';
};

export type EndShot = {
	kind: 'end';
	i: number;
	from: number;
	frames: number;
	logo: string;
	logoW: number;
	logoH: number;
	tagline: string;
};

export type Shot = ClipShot | BlackShot | CardShot | EndShot;

export type IntroProps = {
	name: string;
	fps: number;
	width: number;
	height: number;
	durationInFrames: number;
	shots: Shot[];
	beat: number[];
	onset: number[];
	fonts: {claim: string; serif: string; mono: string};
	grain: number;
	intensity: number;
};
