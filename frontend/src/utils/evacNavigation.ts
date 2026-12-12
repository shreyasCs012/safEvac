export type NavStep = {
  index: number;
  icon: string;
  instruction: string;
  startM: number;
  endM: number;
  distanceM: number;
};

const RAD = Math.PI / 180;

export function haversineM(a: number[], b: number[]): number {
  const R = 6371000;
  const dLat = (b[1] - a[1]) * RAD;
  const dLon = (b[0] - a[0]) * RAD;
  const p1 = a[1] * RAD;
  const p2 = b[1] * RAD;
  const h =
    Math.sin(dLat / 2) ** 2 +
    Math.cos(p1) * Math.cos(p2) * Math.sin(dLon / 2) ** 2;
  return 2 * R * Math.asin(Math.min(1, Math.sqrt(h)));
}

export function bearingDeg(a: number[], b: number[]): number {
  const p1 = a[1] * RAD;
  const p2 = b[1] * RAD;
  const dLon = (b[0] - a[0]) * RAD;
  const y = Math.sin(dLon) * Math.cos(p2);
  const x =
    Math.cos(p1) * Math.sin(p2) -
    Math.sin(p1) * Math.cos(p2) * Math.cos(dLon);
  return ((Math.atan2(y, x) * 180) / Math.PI + 360) % 360;
}

function compassWord(deg: number): string {
  const dirs = [
    "north",
    "northeast",
    "east",
    "southeast",
    "south",
    "southwest",
    "west",
    "northwest",
  ];
  return dirs[Math.round(deg / 45) % 8];
}

function signedTurnAngle(prevDeg: number, nextDeg: number): number {
  let diff = ((nextDeg - prevDeg + 540) % 360) - 180;
  if (diff < -180) diff += 360;
  return diff;
}

export function buildTurnByTurnSteps(
  coords: number[][],
  shelterName: string
): { steps: NavStep[]; totalM: number } {
  if (coords.length < 2) {
    return {
      totalM: 0,
      steps: [
        {
          index: 0,
          icon: "✓",
          instruction: `Arrive at ${shelterName}`,
          startM: 0,
          endM: 0,
          distanceM: 0,
        },
      ],
    };
  }

  // Compute per-segment lengths and bearings
  const segLens: number[] = [];
  const segBearings: number[] = [];
  let totalM = 0;
  for (let i = 0; i < coords.length - 1; i++) {
    const len = haversineM(coords[i], coords[i + 1]);
    segLens.push(len);
    segBearings.push(bearingDeg(coords[i], coords[i + 1]));
    totalM += len;
  }

  // Group collinear segments into clean human turn-by-turn steps
  const steps: NavStep[] = [];
  let curStartM = 0;
  let curDist = 0;
  let curBearing = segBearings[0];
  let curIcon = "↑";
  let curAction = `Head ${compassWord(curBearing)}`;

  const flushStep = (endM: number) => {
    const rounded = Math.max(10, Math.round(curDist / 5) * 5);
    steps.push({
      index: steps.length,
      icon: curIcon,
      instruction: `${curAction} for ${rounded} m`,
      startM: curStartM,
      endM,
      distanceM: curDist,
    });
  };

  let accM = 0;
  for (let i = 0; i < segLens.length; i++) {
    const len = segLens[i];
    const brg = segBearings[i];
    if (i > 0 && len >= 8) {
      const turn = signedTurnAngle(curBearing, brg);
      if (Math.abs(turn) >= 34 && curDist >= 25) {
        flushStep(accM);
        curStartM = accM;
        curDist = 0;
        if (turn > 125 || turn < -125) {
          curIcon = "↺";
          curAction = "Make a U-turn";
        } else if (turn >= 55) {
          curIcon = "↱";
          curAction = "Turn right";
        } else if (turn >= 34) {
          curIcon = "↗";
          curAction = "Keep right";
        } else if (turn <= -55) {
          curIcon = "↰";
          curAction = "Turn left";
        } else {
          curIcon = "↖";
          curAction = "Keep left";
        }
        curBearing = brg;
      }
    }
    curDist += len;
    accM += len;
  }
  if (curDist > 0 || steps.length === 0) {
    flushStep(totalM);
  }
  steps.push({
    index: steps.length,
    icon: "✓",
    instruction: `You have arrived at ${shelterName} (safer shelter outside mapped flood)`,
    startM: totalM,
    endM: totalM,
    distanceM: 0,
  });

  return { steps, totalM };
}

export function interpolateAlongRoute(
  coords: number[][],
  progress: number
): { coord: [number, number]; travelledM: number; totalM: number } {
  if (coords.length === 0) {
    return { coord: [91.745, 26.1903], travelledM: 0, totalM: 0 };
  }
  if (coords.length === 1) {
    return { coord: [coords[0][0], coords[0][1]], travelledM: 0, totalM: 0 };
  }
  const segLens: number[] = [];
  let totalM = 0;
  for (let i = 0; i < coords.length - 1; i++) {
    const d = haversineM(coords[i], coords[i + 1]);
    segLens.push(d);
    totalM += d;
  }
  const clamped = Math.max(0, Math.min(1, progress));
  const targetM = clamped * totalM;
  let acc = 0;
  for (let i = 0; i < segLens.length; i++) {
    const seg = segLens[i];
    if (acc + seg >= targetM && seg > 0) {
      const f = (targetM - acc) / seg;
      const lon = coords[i][0] + (coords[i + 1][0] - coords[i][0]) * f;
      const lat = coords[i][1] + (coords[i + 1][1] - coords[i][1]) * f;
      return { coord: [lon, lat], travelledM: targetM, totalM };
    }
    acc += seg;
  }
  const last = coords[coords.length - 1];
  return { coord: [last[0], last[1]], travelledM: totalM, totalM };
}

function pickFriendlyCompanionVoice(): SpeechSynthesisVoice | null {
  if (typeof window === "undefined" || !("speechSynthesis" in window)) return null;
  const voices = window.speechSynthesis.getVoices();
  if (!voices.length) return null;
  const preferred = [
    /google.*english.*india/i,
    /neerja|heera|zira|samantha|aria|jenny|karen|tessa|victoria|google uk english female|google us english/i,
    /female/i,
    /en[-_](IN|GB|US)/i,
  ];
  for (const pat of preferred) {
    const match = voices.find((v) => pat.test(v.name) || pat.test(v.lang));
    if (match) return match;
  }
  return voices.find((v) => v.lang.toLowerCase().startsWith("en")) ?? voices[0];
}

export function speakInstruction(
  text: string,
  opts?: {
    characterStyle?: boolean;
    onStart?: () => void;
    onEnd?: () => void;
  }
): void {
  if (typeof window === "undefined" || !("speechSynthesis" in window)) return;
  try {
    window.speechSynthesis.cancel();
    const utter = new SpeechSynthesisUtterance(text);
    const voice = pickFriendlyCompanionVoice();
    if (voice) utter.voice = voice;
    utter.lang = voice?.lang || "en-IN";
    if (opts?.characterStyle) {
      // Cheerful, warm companion tone for the pixel medic character
      utter.pitch = 1.24;
      utter.rate = 1.04;
    } else {
      utter.rate = 1.02;
      utter.pitch = 1.0;
    }
    utter.onstart = () => opts?.onStart?.();
    utter.onend = () => opts?.onEnd?.();
    utter.onerror = () => opts?.onEnd?.();
    window.speechSynthesis.speak(utter);
  } catch {
    opts?.onEnd?.();
  }
}

export function stopSpeech(): void {
  if (typeof window === "undefined" || !("speechSynthesis" in window)) return;
  try {
    window.speechSynthesis.cancel();
  } catch {
    // Ignore
  }
}
