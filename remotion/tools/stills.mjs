// One bundle, many stills: node tools/stills.mjs <props.json> <publicDir> <outDir> <frame,frame,...> [browser] [gl]
import {bundle} from '@remotion/bundler';
import {renderStill, selectComposition} from '@remotion/renderer';
import fs from 'node:fs';
import path from 'node:path';

const [props, publicDir, outDir, frames, browser, gl] = process.argv.slice(2);
const inputProps = JSON.parse(fs.readFileSync(props, 'utf8'));
const serveUrl = await bundle({entryPoint: path.resolve('src/index.ts'), publicDir: path.resolve(publicDir)});
const opts = {serveUrl, inputProps, browserExecutable: browser || null, chromiumOptions: gl ? {gl} : {}};
const composition = await selectComposition({...opts, id: 'ColdOpen'});
fs.mkdirSync(outDir, {recursive: true});
for (const f of frames.split(',').map(Number)) {
	const frame = Math.min(composition.durationInFrames - 1, Math.max(0, f));
	const output = path.join(outDir, `still_${String(frame).padStart(4, '0')}.jpg`);
	await renderStill({...opts, composition, frame, output, imageFormat: 'jpeg', jpegQuality: 90});
	console.log('still ->', output);
}
