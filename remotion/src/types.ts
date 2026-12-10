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
	/** 'black' = matte png drawn as a black overlay; 'defocus' = png masks a blurred + dimmed plate copy */
	matteMode?: 'black' | 'defocus';
	matteBlur?: number;
	matteDim?: number;
	/** progressive defocus: stacked masks, each blurrier + darker (remokit builds them) */
	matteLayers?: {mask: string; blur: number; dim: number}[];
	firstWord: number;
	words: Word[];
	pages: {page: number; start: number}[];
	textBox: [number, number];
	/** source y from which the plate is faded to black (hides a burned-in lower third / ticker) */
	maskBelow?: number | null;
	/** placed plate (2026-12-09): the clean source rect (rect0) drawn at uniform zoom H/rect.h from output x; the
	 * rest of the 16:9 frame is a blurred, dimmed fill of the same rect; `fill` = which side gets the feathered edge */
	place?: {x: number; fill: 'left' | 'right' | 'none'; feather: number; blur: number; dim: number} | null;
	index: number;
	last: boolean;
	tag: {name?: string; role?: string};
	/** --hold-tags: frames since this speaker's tag run began, and the run's length (tag types once, holds across jump cuts) */
	tagFrom?: number;
	tagTotal?: number;
	tagIndex?: number;
	/** --plain-jumps: same-speaker jump cut, no entry animation */
	plainCut?: boolean;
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
	/** --steady: no highlight kick / music-onset pulse on the plate once a shot has settled */
	steady?: boolean;
	/** --no-sweep: no diagonal light pass across the plate at a shot entry */
	noSweep?: boolean;
};
