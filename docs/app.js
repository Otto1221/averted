// Browser sketch of Averted. Camera -> MediaPipe face landmarks -> MirrorBrain -> CSS transform.
import { MirrorBrain, MotionLimiter } from "./behavior.js";

const MP_VERSION = "1.3.0";
const MP_URL = `https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@${MP_VERSION}`;
const MODEL_URL =
  "https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task";

const HFOV = 60;            // typical laptop webcam, degrees
const EYE_GAP_M = 0.063;    // average distance between the outer eye corners is a bit more; fine for near/far
const FACING_ON = 15;       // head turns within this many degrees of straight on: now looking at it
const FACING_OFF = 22;      // head turns past this: no longer looking (the gap stops flicker)
const SMOOTH = 0.35;        // 0..1, how quickly the smoothed position follows the raw one
const VISIBLE_DEG = 22;     // how closely the mirror must point at you before you see yourself

// A laptop is much closer than a gallery, so squeeze the distances.
const deskConfig = { near: 0.3, far: 1.1 };

const $ = (id) => document.getElementById(id);
const mirror = $("mirror"), video = $("video"), stateEl = $("state"), hint = $("hint"), gazeBox = $("gaze");

let brain = new MirrorBrain({ ...deskConfig, useGaze: gazeBox.checked });
const pan = new MotionLimiter(0), tilt = new MotionLimiter(0);
let mode = null;            // "camera" | "mouse"
let landmarker = null;
let viewer = null;          // latest {azimuth, distance, facing} or null
let lastT = performance.now();
let smoothed = null;        // the closest face, steadied against detector jitter
let noFaceSince = null;

gazeBox.addEventListener("change", () => {
  brain = new MirrorBrain({ ...deskConfig, useGaze: gazeBox.checked });
});

// ---------- camera ----------
async function startCamera() {
  hint.textContent = "loading face tracking...";
  const stream = await navigator.mediaDevices.getUserMedia({ video: { width: 640, height: 480, facingMode: "user" }, audio: false });
  video.srcObject = stream;
  await video.play();
  const { FaceLandmarker, FilesetResolver } = await import(`${MP_URL}/vision_bundle.mjs`);
  const files = await FilesetResolver.forVisionTasks(`${MP_URL}/wasm`);
  const options = (delegate) => ({
    baseOptions: { modelAssetPath: MODEL_URL, delegate },
    runningMode: "VIDEO",
    numFaces: 3,
    outputFacialTransformationMatrixes: true,
  });
  try {
    landmarker = await FaceLandmarker.createFromOptions(files, options("GPU"));
  } catch (err) {
    console.warn("GPU face tracking unavailable, using CPU", err);
    landmarker = await FaceLandmarker.createFromOptions(files, options("CPU"));
  }
  mode = "camera";
  hint.textContent = "move around, then try looking away";
}

function readFaces(now) {
  const res = landmarker.detectForVideo(video, now);
  const W = video.videoWidth || 640;
  const fpx = (W / 2) / Math.tan((HFOV * Math.PI) / 360);
  const viewers = [];
  (res.faceLandmarks || []).forEach((lm, i) => {
    const l = lm[33], r = lm[263], nose = lm[1];
    const iodPx = Math.hypot((l.x - r.x) * W, (l.y - r.y) * (video.videoHeight || 480));
    const cx = (l.x + r.x) / 2;
    // Raw camera frame: you moving to your right shows up on the left of the image.
    const azimuth = (0.5 - cx) * HFOV;
    const distance = (fpx * EYE_GAP_M) / Math.max(iodPx, 1);
    let yaw;
    const m = res.facialTransformationMatrixes && res.facialTransformationMatrixes[i];
    if (m && m.data && m.data.length >= 11) {
      // Yaw magnitude from the rotation part; the sign doesn't matter for "facing".
      yaw = (Math.atan2(m.data[8], m.data[10]) * 180) / Math.PI;
    } else {
      // Fallback: how far the nose sits off the middle of the eyes.
      yaw = ((nose.x - cx) / Math.max(Math.abs(l.x - r.x), 1e-3)) * 90;
    }
    viewers.push({ azimuth, distance, yaw: Math.abs(yaw) });
  });
  if (!viewers.length) { smoothed = null; return []; }
  // Only the closest face matters. Smooth it, with hysteresis on "facing".
  const v = viewers.reduce((a, b) => (b.distance < a.distance ? b : a));
  if (!smoothed || Math.abs(v.azimuth - smoothed.azimuth) > 15) {
    smoothed = { azimuth: v.azimuth, distance: v.distance, facing: v.yaw < FACING_ON };
  } else {
    smoothed = {
      azimuth: smoothed.azimuth + SMOOTH * (v.azimuth - smoothed.azimuth),
      distance: smoothed.distance + SMOOTH * (v.distance - smoothed.distance),
      facing: smoothed.facing ? v.yaw < FACING_OFF : v.yaw < FACING_ON,
    };
  }
  return [smoothed];
}

// ---------- mouse fallback ----------
let mouse = null, lookingAway = false;
function startMouse() {
  mode = "mouse";
  hint.textContent = "the mouse is you: left/right to move, up/down for distance, hold space to look away";
  window.addEventListener("mousemove", (e) => { mouse = { x: e.clientX / innerWidth, y: e.clientY / innerHeight }; });
  window.addEventListener("mouseleave", () => { mouse = null; });
  window.addEventListener("keydown", (e) => { if (e.code === "Space") { lookingAway = true; e.preventDefault(); } });
  window.addEventListener("keyup", (e) => { if (e.code === "Space") lookingAway = false; });
}
function readMouse() {
  if (!mouse) return [];
  return [{ azimuth: (mouse.x - 0.5) * 2 * 45, distance: 0.3 + mouse.y * 0.9, facing: !lookingAway }];
}

// ---------- render loop ----------
function frame(now) {
  const dt = Math.min((now - lastT) / 1000, 0.1);
  lastT = now;

  let viewers = [];
  if (mode === "camera" && landmarker && video.readyState >= 2) {
    try {
      viewers = readFaces(now);
    } catch (err) {
      console.warn(err);
    }
    if (viewers.length) noFaceSince = null;
    else if (noFaceSince === null) noFaceSince = now;
    hint.textContent = noFaceSince !== null && now - noFaceSince > 4000
      ? "can't see a face: sit in front of the camera, with some light on you"
      : "move around, then try looking away";
  }
  else if (mode === "mouse") viewers = readMouse();
  viewer = viewers.length ? viewers.reduce((a, b) => (b.distance < a.distance ? b : a)) : null;

  const cmd = brain.update(viewers, dt);
  const p = pan.step(cmd.pan, cmd.maxSpeed, cmd.maxAccel, dt);
  const t = tilt.step(cmd.tilt, cmd.maxSpeed, cmd.maxAccel, dt);
  mirror.style.transform = `rotateY(${p}deg) rotateX(${-t}deg)`;

  // You only see yourself when the mirror points at you.
  const seen = viewer ? Math.max(0, 1 - Math.abs(p - viewer.azimuth) / VISIBLE_DEG) : 0;
  if (mode === "camera") video.style.opacity = seen.toFixed(3);
  // Without a camera there's no reflection to show, so the glass brightens instead.
  else mirror.style.filter = `brightness(${(1 + 0.6 * seen).toFixed(3)})`;
  stateEl.textContent = cmd.state;

  requestAnimationFrame(frame);
}

$("useCamera").addEventListener("click", async () => {
  $("start").remove();
  try {
    await startCamera();
  } catch (err) {
    console.error(err);
    if (video.srcObject) video.srcObject.getTracks().forEach((t) => t.stop());
    startMouse();
    hint.textContent = "couldn't start face tracking here, so the mouse is you: move it around, hold space to look away";
  }
});
$("useMouse").addEventListener("click", () => { $("start").remove(); startMouse(); });

requestAnimationFrame(frame);
