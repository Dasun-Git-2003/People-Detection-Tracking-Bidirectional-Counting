import { useState, type RefObject } from "react";
import { Maximize, Pause, Play, RotateCcw } from "lucide-react";
import { formatTimestamp } from "../utils/geometry";

interface VideoPlayerProps {
  videoRef: RefObject<HTMLVideoElement>;
  videoUrl: string;
  filename?: string;
  currentTime: number;
  duration: number;
  isPlaying: boolean;
}

const SPEED_OPTIONS = [0.5, 1, 1.5, 2];

export function VideoPlayer({
  videoRef,
  videoUrl,
  filename,
  currentTime,
  duration,
  isPlaying,
}: VideoPlayerProps) {
  const [playbackRate, setPlaybackRate] = useState(1);

  const togglePlay = () => {
    const vid = videoRef.current;
    if (!vid) return;
    if (vid.paused) {
      void vid.play();
    } else {
      vid.pause();
    }
  };

  const handleRestart = () => {
    const vid = videoRef.current;
    if (!vid) return;
    vid.currentTime = 0;
    void vid.play();
  };

  const handleSeek = (nextTime: number) => {
    const vid = videoRef.current;
    if (!vid) return;
    vid.currentTime = nextTime;
  };

  const cycleSpeed = () => {
    const idx = SPEED_OPTIONS.indexOf(playbackRate);
    const nextRate = SPEED_OPTIONS[(idx + 1) % SPEED_OPTIONS.length];
    setPlaybackRate(nextRate);
    const vid = videoRef.current;
    if (vid) vid.playbackRate = nextRate;
  };

  const handleFullscreen = () => {
    const vid = videoRef.current;
    if (!vid) return;
    if (vid.requestFullscreen) {
      void vid.requestFullscreen();
    }
  };

  const safeDuration = Math.max(duration, 0.01);
  const progressPct = Math.min(100, Math.max(0, (currentTime / safeDuration) * 100));

  return (
    <div className="glass-panel overflow-hidden rounded-2xl p-2.5">
      <div className="relative overflow-hidden rounded-xl bg-slate-950">
        {filename && (
          <div className="pointer-events-none absolute left-3 top-3 z-10 rounded-lg bg-[#161E3A]/85 px-2.5 py-1 text-[11px] font-semibold text-white backdrop-blur">
            {filename}
          </div>
        )}

        <video
          ref={videoRef}
          src={videoUrl}
          playsInline
          preload="metadata"
          onClick={togglePlay}
          className="mx-auto max-h-[340px] w-full cursor-pointer object-contain 2xl:max-h-[440px]"
        />

        {/* Sleek dark bottom player bar with vibrant purple scrubber matching mockup */}
        <div className="flex flex-wrap items-center gap-2.5 bg-[#161E3A]/95 px-3 py-2 text-white">
          <button
            type="button"
            onClick={togglePlay}
            className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-white/10 text-white transition hover:bg-[#7C3AED]"
            aria-label={isPlaying ? "Pause video" : "Play video"}
          >
            {isPlaying ? <Pause className="h-3.5 w-3.5" /> : <Play className="h-3.5 w-3.5 fill-current" />}
          </button>

          <button
            type="button"
            onClick={handleRestart}
            className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-white/10 text-slate-200 transition hover:bg-white/20 hover:text-white"
            aria-label="Restart video"
            title="Restart from 00:00"
          >
            <RotateCcw className="h-3.5 w-3.5" />
          </button>

          <input
            type="range"
            min={0}
            max={safeDuration}
            step={0.01}
            value={Math.min(currentTime, safeDuration)}
            onChange={(e) => handleSeek(parseFloat(e.target.value))}
            aria-label="Seek video timeline"
            className="player-range min-w-[110px] flex-1"
            style={{
              background: `linear-gradient(90deg, #8B5CF6 0%, #A78BFA ${progressPct}%, rgba(255,255,255,0.22) ${progressPct}%)`,
            }}
          />

          <span className="font-mono text-[11px] text-slate-200">
            {formatTimestamp(currentTime)} / {formatTimestamp(duration)}
          </span>

          <button
            type="button"
            onClick={cycleSpeed}
            className="rounded-md border border-white/20 bg-white/10 px-2 py-0.5 font-mono text-[11px] font-semibold text-white transition hover:bg-white/20"
            title="Change playback speed"
          >
            {playbackRate.toFixed(1)}x
          </button>

          <button
            type="button"
            onClick={handleFullscreen}
            className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-white/10 text-slate-200 transition hover:bg-white/20 hover:text-white"
            aria-label="Fullscreen video"
          >
            <Maximize className="h-3.5 w-3.5" />
          </button>
        </div>
      </div>
    </div>
  );
}
