import { useEffect, useMemo, useState, type RefObject } from "react";
import type { CrossingEvent } from "../types";
import { computeCountsAtTime, type PlaybackCounts } from "../utils/geometry";

export interface UsePlaybackCountsResult extends PlaybackCounts {
  currentTime: number;
  duration: number;
  isPlaying: boolean;
}

export function usePlaybackCounts(
  videoRef: RefObject<HTMLVideoElement>,
  events: CrossingEvent[],
  videoUrl = "",
  fallbackDuration = 0
): UsePlaybackCountsResult {
  const [currentTime, setCurrentTime] = useState(0);
  const [duration, setDuration] = useState(fallbackDuration);
  const [isPlaying, setIsPlaying] = useState(false);

  useEffect(() => {
    setCurrentTime(0);
    setDuration(fallbackDuration);
    setIsPlaying(false);
  }, [events, videoUrl, fallbackDuration]);

  useEffect(() => {
    const video = videoRef.current;
    if (!video || !videoUrl) return;

    let frameHandle: number | null = null;
    let active = true;

    const syncFromVideo = () => {
      if (!active) return;
      setCurrentTime(video.currentTime || 0);
      if (Number.isFinite(video.duration) && video.duration > 0) {
        setDuration(video.duration);
      }
    };

    const scheduleFrameCallback = () => {
      if (!active || typeof video.requestVideoFrameCallback !== "function") return;
      frameHandle = video.requestVideoFrameCallback((_now, metadata) => {
        if (!active) return;
        setCurrentTime(metadata.mediaTime ?? video.currentTime ?? 0);
        scheduleFrameCallback();
      });
    };

    const onPlay = () => {
      setIsPlaying(true);
      syncFromVideo();
    };
    const onPause = () => {
      setIsPlaying(false);
      syncFromVideo();
    };
    const onEnded = () => {
      setIsPlaying(false);
      const endTime =
        Number.isFinite(video.duration) && video.duration > 0
          ? video.duration
          : fallbackDuration;
      setCurrentTime(endTime);
    };

    video.addEventListener("timeupdate", syncFromVideo);
    video.addEventListener("seeked", syncFromVideo);
    video.addEventListener("loadedmetadata", syncFromVideo);
    video.addEventListener("play", onPlay);
    video.addEventListener("pause", onPause);
    video.addEventListener("ended", onEnded);

    scheduleFrameCallback();
    syncFromVideo();

    return () => {
      active = false;
      video.removeEventListener("timeupdate", syncFromVideo);
      video.removeEventListener("seeked", syncFromVideo);
      video.removeEventListener("loadedmetadata", syncFromVideo);
      video.removeEventListener("play", onPlay);
      video.removeEventListener("pause", onPause);
      video.removeEventListener("ended", onEnded);
      if (frameHandle !== null && typeof video.cancelVideoFrameCallback === "function") {
        video.cancelVideoFrameCallback(frameHandle);
      }
    };
  }, [videoRef, videoUrl, fallbackDuration]);

  const counts = useMemo(
    () => computeCountsAtTime(events, currentTime),
    [events, currentTime]
  );

  return {
    ...counts,
    currentTime,
    duration,
    isPlaying,
  };
}
