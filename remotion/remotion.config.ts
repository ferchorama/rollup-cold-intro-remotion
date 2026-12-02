import {Config} from '@remotion/cli/config';

// Deliverable is re-encoded by remokit.py (libx264 CRF 15 + BT.709 + faststart), so the
// Remotion pass is a near-lossless intermediate.
Config.setVideoImageFormat('jpeg');
Config.setJpegQuality(95);
Config.setCodec('h264');
Config.setCrf(10);
Config.setPixelFormat('yuv420p');
Config.setColorSpace('bt709');
Config.setOverwriteOutput(true);
