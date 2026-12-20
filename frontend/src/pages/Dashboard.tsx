import { useEffect, useRef } from "react";
import {
  AlertTriangle,
  ArrowDown,
  ArrowLeftRight,
  ArrowUp,
  BarChart3,
  Box,
  Check,
  CheckCircle2,
  Clock,
  Cpu,
  Download,
  Film,
  HardDrive,
  Monitor,
  Play,
  RotateCcw,
  Scan,
  SlidersHorizontal,
  Zap,
} from "lucide-react";
import { BoundaryEditor } from "../components/BoundaryEditor";
import { ErrorMessage } from "../components/ErrorMessage";
import { EventHistory } from "../components/EventHistory";
import { Sidebar, type NavTab } from "../components/layout/Sidebar";
import { ProcessingStatus } from "../components/ProcessingStatus";
import { StatisticsCards } from "../components/StatisticsCards";
import { VideoPlayer } from "../components/VideoPlayer";
import { VideoUpload } from "../components/VideoUpload";
import { usePlaybackCounts } from "../hooks/usePlaybackCounts";
import { applyAccuracyMode, useVideoProcessing } from "../hooks/useVideoProcessing";
import { resolveApiUrl } from "../services/api";
import type {
  AccuracyMode,
  AnchorType,
  EnhancementChoice,
  EntrySide,
  HealthInfo,
  ModelChoice,
  TrackerChoice,
  WorkflowStage,
} from "../types";
import { formatBytes, isBoundaryValid } from "../utils/geometry";
import { AboutPage } from "./AboutPage";
import { SettingsPage } from "./SettingsPage";

interface DashboardProps {
  health: HealthInfo | null;
  activeTab: NavTab;
  onSelectTab: (tab: NavTab) => void;
}

const WORKFLOW_STEPS: { id: WorkflowStage; number: number; label: string }[] = [
  { id: "upload", number: 1, label: "Upload Video" },
  { id: "configure", number: 2, label: "Configure Boundary" },
  { id: "processing", number: 3, label: "Processing" },
  { id: "results", number: 4, label: "Results" },
];

export function Dashboard({ health, activeTab, onSelectTab }: DashboardProps) {
  const {
    stage,
    videoMeta,
    config,
    setConfig,
    jobStatus,
    results,
    uploading,
    uploadProgress,
    error,
    clearError,
    handleUpload,
    startAnalysis,
    cancelAnalysis,
    resetAll,
  } = useVideoProcessing();

  const videoRef = useRef<HTMLVideoElement | null>(null);

  useEffect(() => {
    if (stage === "processing" && activeTab === "results") {
      onSelectTab("analyze");
    }
  }, [stage, activeTab, onSelectTab]);

  const playback = usePlaybackCounts(
    videoRef,
    results?.events ?? [],
    results?.video_url ? resolveApiUrl(results.video_url) : "",
    results?.statistics.video_duration_seconds ?? 0
  );

  const handleSeekToEvent = (timestampSeconds: number) => {
    const vid = videoRef.current;
    if (!vid) return;
    const maxDuration =
      Number.isFinite(vid.duration) && vid.duration > 0
        ? vid.duration
        : results?.statistics.video_duration_seconds ?? timestampSeconds + 0.005;
    vid.currentTime = Math.min(maxDuration, Math.max(0, timestampSeconds + 0.005));
  };

  const canStart =
    Boolean(videoMeta) && isBoundaryValid(config.boundary) && stage !== "processing";
  const currentStepIndex = WORKFLOW_STEPS.findIndex((s) => s.id === stage);
  const hasResults = Boolean(results);

  const processingTimeDisplay = results
    ? results.statistics.processing_time_seconds
    : stage === "processing" && jobStatus
      ? jobStatus.elapsed_seconds
      : null;

  const processedFramesDisplay = results
    ? results.statistics.processed_frames
    : jobStatus
      ? jobStatus.processed_frames
      : null;

  const totalFramesDisplay = results
    ? results.statistics.total_frames
    : jobStatus
      ? jobStatus.total_frames
      : videoMeta?.frame_count ?? null;

  const shortDevice = results
    ? `${results.statistics.device}${
        results.statistics.device === "CUDA"
          ? ` (${results.statistics.hardware_name.slice(0, 18)})`
          : ""
      }`
    : health?.device || "CPU";

  const tolPct = Math.round((config.tolerance_pixels / 60) * 100);
  const confPct = Math.round(((config.confidence - 0.05) / 0.7) * 100);
  const isHeavyCpu =
    !health?.cuda_available &&
    (config.accuracy_mode === "high_accuracy" ||
      config.imgsz >= 1280 ||
      ["yolo11m.pt", "yolo11l.pt", "yolo11x.pt"].includes(config.model_name));

  return (
    <div className="flex w-full flex-1 flex-col lg:flex-row">
      {/* Deep Navy Left Sidebar */}
      <Sidebar
        activeTab={activeTab}
        hasResults={hasResults}
        onSelectTab={onSelectTab}
      />

      {/* Main White-Canvas Workspace */}
      <main className="min-w-0 flex-1 p-3 sm:p-4">
        {error && (
          <div className="mb-3">
            <ErrorMessage message={error} onDismiss={clearError} />
          </div>
        )}

        {/* SETTINGS PAGE */}
        {activeTab === "settings" && (
          <SettingsPage
            config={config}
            health={health}
            onChangeConfig={setConfig}
          />
        )}

        {/* ABOUT / DOCUMENTATION PAGE */}
        {activeTab === "about" && <AboutPage health={health} />}

        {/* RESULTS PAGE (empty state before first analysis) */}
        {activeTab === "results" && !results && (
          <div className="glass-panel flex min-h-[420px] flex-col items-center justify-center rounded-2xl p-8 text-center">
            <div className="mb-4 flex h-14 w-14 items-center justify-center rounded-2xl bg-violet-100 text-[#7C3AED]">
              <BarChart3 className="h-7 w-7" />
            </div>
            <h2 className="text-lg font-extrabold text-[#1E2952]">No Analysis Results Yet</h2>
            <p className="mt-1.5 max-w-md text-xs text-slate-500">
              Upload an MP4 video, configure your counting boundary, and run AI analysis to view
              annotated playback, synchronized IN/OUT totals, and crossing events here.
            </p>
            <button
              type="button"
              onClick={() => onSelectTab("analyze")}
              className="mt-6 inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-[#6366F1] via-[#7C3AED] to-[#9333EA] px-5 py-2.5 text-xs font-bold text-white shadow-[0_6px_18px_rgba(124,58,237,0.3)] transition hover:brightness-110"
            >
              <Play className="h-3.5 w-3.5 fill-current" />
              Go to Video Analysis
            </button>
          </div>
        )}

        {/* VIDEO ANALYSIS / RESULTS COMMAND CENTER */}
        {(activeTab === "analyze" || (activeTab === "results" && results)) && (
          <div className="flex flex-col gap-3 xl:flex-row">
            {/* Left Control Column (Steps + Counting Configuration) */}
            {activeTab === "analyze" && (
              <div className="flex w-full shrink-0 flex-col gap-3 xl:w-[248px]">
                {/* Vertical 4-Step Workflow Card matching mockup */}
                <div className="glass-panel rounded-2xl p-3 space-y-1.5">
                  {WORKFLOW_STEPS.map((step, idx) => {
                    const isDone = idx < currentStepIndex || (step.id === "results" && hasResults);
                    const isCurrent = idx === currentStepIndex;
                    return (
                      <div
                        key={step.id}
                        className={`flex items-center justify-between rounded-xl px-2.5 py-2 text-xs font-semibold transition ${
                          isCurrent
                            ? "bg-gradient-to-r from-[#7C3AED] to-[#8B5CF6] text-white shadow-[0_4px_14px_rgba(124,58,237,0.35)]"
                            : isDone
                              ? "text-[#1E2952]"
                              : "text-slate-500"
                        }`}
                      >
                        <div className="flex items-center gap-2.5">
                          <span
                            className={`flex h-6 w-6 items-center justify-center rounded-full text-[11px] font-bold ${
                              isCurrent
                                ? "bg-white text-[#7C3AED]"
                                : isDone
                                  ? "border-2 border-[#7C3AED] text-[#7C3AED]"
                                  : "border border-slate-300 text-slate-500"
                            }`}
                          >
                            {step.number}
                          </span>
                          <span>{step.label}</span>
                        </div>
                        {isDone && !isCurrent && (
                          <span className="flex h-5 w-5 items-center justify-center rounded-full bg-[#1E2952] text-white">
                            <Check className="h-3 w-3 stroke-[2.5]" />
                          </span>
                        )}
                      </div>
                    );
                  })}
                </div>

                {/* Counting Configuration Card matching mockup */}
                <div className="glass-panel flex-1 rounded-2xl p-3.5 space-y-3">
                  <div className="flex items-center gap-2 border-b border-indigo-100 pb-2.5">
                    <SlidersHorizontal className="h-4 w-4 text-[#7C3AED]" />
                    <h2 className="text-xs font-bold text-[#1E2952]">
                      Counting Configuration
                    </h2>
                  </div>

                  {/* Accuracy Mode Selector */}
                  <div className="space-y-1.5">
                    <label htmlFor="acc-mode" className="block text-[11px] font-semibold text-slate-700">
                      Accuracy Mode
                    </label>
                    <select
                      id="acc-mode"
                      value={config.accuracy_mode}
                      onChange={(e) =>
                        setConfig(applyAccuracyMode(config, e.target.value as AccuracyMode))
                      }
                      className="w-full rounded-xl border border-violet-200 bg-violet-50/70 px-2.5 py-2 text-xs font-bold text-[#1E2952] focus:border-[#7C3AED] focus:bg-white focus:outline-none"
                    >
                      <option value="fast">Fast (YOLO11n · 640px)</option>
                      <option value="balanced">Balanced (YOLO11s · 960px)</option>
                      <option value="high_accuracy">High Accuracy (YOLO11m · 1280px)</option>
                      <option value="custom">Custom (Manual Tuning)</option>
                    </select>
                    {isHeavyCpu && (
                      <div className="flex items-start gap-1.5 rounded-lg border border-amber-200 bg-amber-50 px-2 py-1.5 text-[10px] leading-snug text-amber-800">
                        <AlertTriangle className="mt-0.5 h-3 w-3 shrink-0 text-amber-600" />
                        <span>High-accuracy mode increases CPU processing time and RAM usage.</span>
                      </div>
                    )}
                  </div>

                  {/* Entry Direction */}
                  <div className="space-y-1.5">
                    <div className="flex items-center justify-between">
                      <label htmlFor="entry-dir" className="text-[11px] font-semibold text-slate-700">
                        Entry Direction (IN)
                      </label>
                      <button
                        type="button"
                        onClick={() =>
                          setConfig({
                            ...config,
                            entry_side: config.entry_side === "positive" ? "negative" : "positive",
                          })
                        }
                        className="inline-flex items-center gap-1 text-[11px] font-semibold text-[#7C3AED] hover:text-[#5B21B6]"
                      >
                        <ArrowLeftRight className="h-3 w-3" />
                        Reverse
                      </button>
                    </div>
                    <select
                      id="entry-dir"
                      value={config.entry_side}
                      onChange={(e) =>
                        setConfig({ ...config, entry_side: e.target.value as EntrySide })
                      }
                      className="w-full rounded-xl border border-indigo-100 bg-[#F8F9FD] px-2.5 py-2 text-xs font-medium text-slate-900 focus:border-[#7C3AED] focus:bg-white focus:outline-none"
                    >
                      <option value="positive">↓ Top → Bottom (+ Side IN)</option>
                      <option value="negative">↑ Bottom → Top (- Side IN)</option>
                    </select>
                  </div>

                  {/* Counting Tolerance */}
                  <div className="space-y-1.5">
                    <div className="flex items-center justify-between text-[11px]">
                      <label htmlFor="tol-ctrl" className="font-semibold text-slate-700">
                        Counting Tolerance
                      </label>
                      <span className="rounded-lg border border-violet-200 bg-violet-50 px-2 py-0.5 font-mono text-[11px] font-bold text-[#6D28D9]">
                        {config.tolerance_pixels} px
                      </span>
                    </div>
                    <input
                      id="tol-ctrl"
                      type="range"
                      min="0"
                      max="60"
                      step="1"
                      value={config.tolerance_pixels}
                      onChange={(e) =>
                        setConfig({
                          ...config,
                          tolerance_pixels: parseInt(e.target.value, 10),
                        })
                      }
                      className="purple-range w-full"
                      style={{
                        background: `linear-gradient(90deg, #7C3AED 0%, #8B5CF6 ${tolPct}%, #E2E8F0 ${tolPct}%)`,
                      }}
                    />
                  </div>

                  {/* Custom Mode Extra Controls */}
                  {config.accuracy_mode === "custom" && (
                    <div className="space-y-2.5 rounded-xl border border-violet-100 bg-violet-50/40 p-2.5">
                      <div className="grid grid-cols-2 gap-2">
                        <label className="block space-y-1">
                          <span className="text-[10px] font-semibold text-slate-600">Model</span>
                          <select
                            value={config.model_name}
                            onChange={(e) =>
                              setConfig({ ...config, model_name: e.target.value as ModelChoice })
                            }
                            className="w-full rounded-lg border border-indigo-100 bg-white px-2 py-1 text-[11px] font-semibold text-[#1E2952]"
                          >
                            <option value="yolo11n.pt">YOLO11n</option>
                            <option value="yolo11s.pt">YOLO11s</option>
                            <option value="yolo11m.pt">YOLO11m</option>
                            <option value="yolo11l.pt">YOLO11l</option>
                            <option value="yolo11x.pt">YOLO11x</option>
                          </select>
                        </label>
                        <label className="block space-y-1">
                          <span className="text-[10px] font-semibold text-slate-600">Size</span>
                          <select
                            value={config.imgsz}
                            onChange={(e) =>
                              setConfig({ ...config, imgsz: parseInt(e.target.value, 10) })
                            }
                            className="w-full rounded-lg border border-indigo-100 bg-white px-2 py-1 text-[11px] font-semibold text-[#1E2952]"
                          >
                            <option value={640}>640px</option>
                            <option value={960}>960px</option>
                            <option value={1280}>1280px</option>
                          </select>
                        </label>
                      </div>

                      <div className="grid grid-cols-2 gap-2">
                        <label className="block space-y-1">
                          <span className="text-[10px] font-semibold text-slate-600">Tracker</span>
                          <select
                            value={config.tracker_type}
                            onChange={(e) =>
                              setConfig({ ...config, tracker_type: e.target.value as TrackerChoice })
                            }
                            className="w-full rounded-lg border border-indigo-100 bg-white px-2 py-1 text-[11px] font-semibold text-[#1E2952]"
                          >
                            <option value="bytetrack">ByteTrack</option>
                            <option value="botsort">BoT-SORT</option>
                          </select>
                        </label>
                        <label className="block space-y-1">
                          <span className="text-[10px] font-semibold text-slate-600">Enhance</span>
                          <select
                            value={config.image_enhancement}
                            onChange={(e) =>
                              setConfig({
                                ...config,
                                image_enhancement: e.target.value as EnhancementChoice,
                              })
                            }
                            className="w-full rounded-lg border border-indigo-100 bg-white px-2 py-1 text-[11px] font-semibold text-[#1E2952]"
                          >
                            <option value="none">None</option>
                            <option value="auto">Auto Low-Light</option>
                            <option value="clahe">CLAHE</option>
                          </select>
                        </label>
                      </div>

                      <div className="space-y-1">
                        <div className="flex items-center justify-between text-[10px]">
                          <span className="font-semibold text-slate-600">Confidence</span>
                          <span className="font-mono font-bold text-[#6D28D9]">
                            {config.confidence.toFixed(2)}
                          </span>
                        </div>
                        <input
                          type="range"
                          min="0.05"
                          max="0.50"
                          step="0.05"
                          value={config.confidence}
                          onChange={(e) =>
                            setConfig({ ...config, confidence: parseFloat(e.target.value) })
                          }
                          className="purple-range w-full"
                          style={{
                            background: `linear-gradient(90deg, #7C3AED 0%, #8B5CF6 ${confPct}%, #E2E8F0 ${confPct}%)`,
                          }}
                        />
                      </div>
                    </div>
                  )}

                  {/* Tracking Anchor */}
                  <div className="space-y-1.5">
                    <label htmlFor="anchor-ctrl" className="block text-[11px] font-semibold text-slate-700">
                      Tracking Anchor
                    </label>
                    <select
                      id="anchor-ctrl"
                      value={config.anchor_type}
                      onChange={(e) =>
                        setConfig({ ...config, anchor_type: e.target.value as AnchorType })
                      }
                      className="w-full rounded-xl border border-indigo-100 bg-[#F8F9FD] px-2.5 py-2 text-xs font-medium text-slate-900 focus:border-[#7C3AED] focus:bg-white focus:outline-none"
                    >
                      <option value="bottom_center">Bottom-Center (Recommended)</option>
                      <option value="center">Bounding Box Center (Overhead)</option>
                    </select>
                  </div>

                  {/* Purple Toggle Switches */}
                  <div className="space-y-2 pt-0.5">
                    {[
                      { key: "show_trajectories" as const, label: "Show Trajectories" },
                      { key: "show_confidence" as const, label: "Show Confidence" },
                      { key: "debug_mode" as const, label: "Detection Debug Mode" },
                    ].map((item) => {
                      const on = config[item.key];
                      return (
                        <div
                          key={item.key}
                          className="flex items-center justify-between text-xs font-medium text-slate-700"
                        >
                          <span>{item.label}</span>
                          <button
                            type="button"
                            role="switch"
                            aria-checked={on}
                            onClick={() => setConfig({ ...config, [item.key]: !on })}
                            className={`relative inline-flex h-5 w-10 shrink-0 items-center rounded-full transition ${
                              on
                                ? "bg-gradient-to-r from-[#6D28D9] to-[#8B5CF6]"
                                : "bg-slate-300"
                            }`}
                          >
                            <span
                              className={`inline-block h-3.5 w-3.5 transform rounded-full bg-white shadow-sm transition ${
                                on ? "translate-x-5" : "translate-x-1"
                              }`}
                            />
                          </button>
                        </div>
                      );
                    })}
                  </div>

                  {/* Vibrant Purple Start AI Analysis Button */}
                  <div className="space-y-2 pt-1.5">
                    <button
                      type="button"
                      disabled={!canStart}
                      onClick={startAnalysis}
                      className="flex w-full items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-[#6366F1] via-[#7C3AED] to-[#9333EA] px-4 py-3 text-xs font-bold text-white shadow-[0_6px_18px_rgba(124,58,237,0.35)] transition hover:brightness-110 disabled:cursor-not-allowed disabled:opacity-45 disabled:shadow-none"
                    >
                      <Play className="h-4 w-4 fill-current" />
                      Start AI Analysis
                    </button>

                    {(videoMeta || results) && (
                      <button
                        type="button"
                        onClick={resetAll}
                        className="flex w-full items-center justify-center gap-1.5 rounded-xl border border-indigo-200 bg-white px-3 py-2 text-[11px] font-semibold text-[#1E2952] transition hover:bg-indigo-50"
                      >
                        <RotateCcw className="h-3.5 w-3.5" />
                        Analyze Another Video
                      </button>
                    )}
                  </div>
                </div>
              </div>
            )}

            {/* Right Main Workspace */}
            <div className="min-w-0 flex-1 space-y-3">
              <StatisticsCards
                hasResults={hasResults}
                isProcessing={stage === "processing"}
                currentIn={playback.inCount}
                currentOut={playback.outCount}
                currentTotal={playback.totalCount}
                finalIn={results?.statistics.in_count ?? 0}
                finalOut={results?.statistics.out_count ?? 0}
                finalTotal={results?.statistics.total_crossings ?? 0}
                processingTimeSeconds={processingTimeDisplay}
                processedFrames={processedFramesDisplay}
                totalFrames={totalFramesDisplay}
                averageFps={results?.statistics.average_processing_fps ?? null}
              />

              {/* Center Stage + Crossing Events Panel */}
              <div className="grid gap-3 xl:grid-cols-12">
                <div className="min-w-0 xl:col-span-7 2xl:col-span-8">
                  {activeTab === "results" && results ? (
                    <VideoPlayer
                      videoRef={videoRef}
                      videoUrl={resolveApiUrl(results.video_url)}
                      filename={videoMeta?.filename}
                      currentTime={playback.currentTime}
                      duration={playback.duration}
                      isPlaying={playback.isPlaying}
                    />
                  ) : stage === "upload" ? (
                    <VideoUpload
                      health={health}
                      uploading={uploading}
                      uploadProgress={uploadProgress}
                      onFileSelected={handleUpload}
                    />
                  ) : stage === "configure" && videoMeta ? (
                    <BoundaryEditor
                      imageUrl={resolveApiUrl(videoMeta.preview_url)}
                      filename={videoMeta.filename}
                      videoWidth={videoMeta.width}
                      videoHeight={videoMeta.height}
                      boundary={config.boundary}
                      entrySide={config.entry_side}
                      tolerancePixels={config.tolerance_pixels}
                      showToleranceZone={config.show_tolerance_zone}
                      onChangeBoundary={(boundary) => setConfig({ ...config, boundary })}
                    />
                  ) : stage === "processing" && jobStatus ? (
                    <ProcessingStatus status={jobStatus} onCancel={cancelAnalysis} />
                  ) : results ? (
                    <VideoPlayer
                      videoRef={videoRef}
                      videoUrl={resolveApiUrl(results.video_url)}
                      filename={videoMeta?.filename}
                      currentTime={playback.currentTime}
                      duration={playback.duration}
                      isPlaying={playback.isPlaying}
                    />
                  ) : null}
                </div>

                <div className="min-w-0 xl:col-span-5 2xl:col-span-4">
                  <EventHistory
                    events={results?.events ?? []}
                    currentTime={playback.currentTime}
                    csvUrl={results ? resolveApiUrl(results.events_csv_url) : null}
                    onSeekToEvent={handleSeekToEvent}
                  />
                </div>
              </div>

              {/* Bottom 3 Info Cards matching reference mockup */}
              <div className="grid gap-3 md:grid-cols-3">
                {/* Card 1: Video Information */}
                <div className="glass-panel rounded-2xl p-4 space-y-2.5">
                  <div className="flex items-center gap-2 text-xs font-bold text-[#1E2952]">
                    <Film className="h-4 w-4 text-[#7C3AED]" />
                    Video Information
                  </div>

                  {videoMeta ? (
                    <div className="flex items-center gap-3">
                      <div className="relative h-20 w-28 shrink-0 overflow-hidden rounded-xl border border-indigo-100 bg-slate-900">
                        <img
                          src={resolveApiUrl(videoMeta.preview_url)}
                          alt="Video preview thumbnail"
                          className="h-full w-full object-cover"
                        />
                      </div>
                      <div className="min-w-0 space-y-1 text-[11px] text-slate-600">
                        <div
                          className="truncate font-bold text-[#1E2952]"
                          title={videoMeta.filename}
                        >
                          {videoMeta.filename}
                        </div>
                        <div className="flex items-center gap-1.5">
                          <Clock className="h-3 w-3 text-[#7C3AED]" />
                          <span>
                            {videoMeta.duration_seconds.toFixed(1)} s ({videoMeta.fps.toFixed(1)} FPS)
                          </span>
                        </div>
                        <div className="flex items-center gap-1.5">
                          <Monitor className="h-3 w-3 text-blue-600" />
                          <span>
                            {videoMeta.width} × {videoMeta.height}
                          </span>
                        </div>
                        <div className="flex items-center gap-1.5">
                          <HardDrive className="h-3 w-3 text-indigo-600" />
                          <span>{formatBytes(videoMeta.file_size_bytes)}</span>
                        </div>
                      </div>
                    </div>
                  ) : (
                    <p className="py-5 text-center text-xs text-slate-400">
                      Upload an MP4 file to inspect resolution, duration, FPS, and file size.
                    </p>
                  )}
                </div>

                {/* Card 2: Analysis Summary */}
                <div className="glass-panel rounded-2xl p-4 space-y-2.5">
                  <div className="flex items-center gap-2 text-xs font-bold text-[#1E2952]">
                    <BarChart3 className="h-4 w-4 text-[#7C3AED]" />
                    Analysis Summary
                  </div>
                  <dl className="space-y-1.5 text-[11px]">
                    <div className="flex items-center justify-between gap-2">
                      <dt className="flex items-center gap-1.5 font-medium text-slate-500">
                        <Box className="h-3.5 w-3.5 text-[#7C3AED]" />
                        Model
                      </dt>
                      <dd className="font-mono font-semibold text-[#1E2952]">
                        {results
                          ? `${results.statistics.model} @ ${results.statistics.imgsz}px`
                          : `${health?.model || "YOLO11s"} @ ${config.imgsz}px`}
                      </dd>
                    </div>
                    <div className="flex items-center justify-between gap-2">
                      <dt className="flex items-center gap-1.5 font-medium text-slate-500">
                        <Scan className="h-3.5 w-3.5 text-blue-600" />
                        Tracker
                      </dt>
                      <dd className="font-mono font-semibold text-[#1E2952]">
                        {results?.statistics.tracker ||
                          (config.tracker_type === "botsort" ? "BoT-SORT" : "ByteTrack")}
                      </dd>
                    </div>
                    <div className="flex items-center justify-between gap-2">
                      <dt className="flex items-center gap-1.5 font-medium text-slate-500">
                        <Cpu className="h-3.5 w-3.5 text-[#7C3AED]" />
                        Device
                      </dt>
                      <dd
                        className="truncate font-mono font-semibold text-[#1E2952]"
                        title={results?.statistics.hardware_name || health?.hardware_name}
                      >
                        {shortDevice}
                        {results?.statistics.peak_memory_mb
                          ? ` (${Math.round(results.statistics.peak_memory_mb)} MB)`
                          : ""}
                      </dd>
                    </div>
                    <div className="flex items-center justify-between gap-2">
                      <dt className="flex items-center gap-1.5 font-medium text-slate-500">
                        <Zap className="h-3.5 w-3.5 text-[#7C3AED]" />
                        Inference FPS
                      </dt>
                      <dd className="font-mono font-bold text-[#6D28D9]">
                        {results
                          ? `${results.statistics.inference_fps.toFixed(1)} FPS`
                          : "—"}
                      </dd>
                    </div>
                    {results && results.statistics.raw_detections_total > 0 && (
                      <div className="mt-1.5 flex flex-wrap items-center justify-between gap-1 border-t border-indigo-100 pt-1.5 font-mono text-[10px] text-slate-500">
                        <span>Raw: {results.statistics.raw_detections_total}</span>
                        <span className="text-emerald-700">
                          Trk: {results.statistics.tracked_detections_total}
                        </span>
                        <span className="text-amber-700">
                          Untrk: {results.statistics.untracked_detections_total}
                        </span>
                        <span className="text-[#6D28D9]">
                          IDs: {results.statistics.unique_tracks_count}
                        </span>
                      </div>
                    )}
                  </dl>
                </div>

                {/* Card 3: Final Results + Vibrant Purple Download Button */}
                <div className="glass-panel flex flex-col justify-between rounded-2xl p-4 space-y-2.5">
                  <div>
                    <div className="flex items-center justify-between gap-2">
                      <div className="flex items-center gap-2 text-xs font-bold text-[#1E2952]">
                        <CheckCircle2 className="h-4 w-4 text-[#7C3AED]" />
                        Final Results
                      </div>
                      <span
                        className={`rounded-full px-2.5 py-0.5 text-[10px] font-bold ${
                          hasResults
                            ? "bg-emerald-100 text-emerald-800"
                            : stage === "processing"
                              ? "bg-violet-100 text-[#6D28D9]"
                              : "bg-slate-100 text-slate-500"
                        }`}
                      >
                        {hasResults
                          ? "✓ Completed"
                          : stage === "processing"
                            ? "Processing"
                            : "Ready"}
                      </span>
                    </div>

                    <dl className="mt-2 space-y-1 text-[11px]">
                      <div className="flex items-center justify-between">
                        <dt className="flex items-center gap-1.5 font-medium text-slate-500">
                          <ArrowDown className="h-3 w-3 text-[#1E2952]" />
                          IN Count
                        </dt>
                        <dd className="font-mono font-bold text-[#1E2952]">
                          {hasResults ? results?.statistics.in_count : "—"}
                        </dd>
                      </div>
                      <div className="flex items-center justify-between">
                        <dt className="flex items-center gap-1.5 font-medium text-slate-500">
                          <ArrowUp className="h-3 w-3 text-[#1E2952]" />
                          OUT Count
                        </dt>
                        <dd className="font-mono font-bold text-[#1E2952]">
                          {hasResults ? results?.statistics.out_count : "—"}
                        </dd>
                      </div>
                      <div className="flex items-center justify-between">
                        <dt className="font-medium text-slate-500">Total Crossings</dt>
                        <dd className="font-mono font-bold text-[#6D28D9]">
                          {hasResults ? results?.statistics.total_crossings : "—"}
                        </dd>
                      </div>
                    </dl>
                  </div>

                  {results ? (
                    <a
                      href={resolveApiUrl(results.video_url)}
                      download
                      className="flex w-full items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-[#6366F1] via-[#7C3AED] to-[#9333EA] px-4 py-2.5 text-xs font-bold text-white shadow-[0_6px_16px_rgba(124,58,237,0.32)] transition hover:brightness-110"
                    >
                      <Download className="h-3.5 w-3.5" />
                      Download Annotated Video
                    </a>
                  ) : (
                    <button
                      type="button"
                      disabled
                      className="flex w-full cursor-not-allowed items-center justify-center gap-2 rounded-xl border border-indigo-100 bg-slate-100 px-4 py-2.5 text-xs font-semibold text-slate-400"
                    >
                      <Download className="h-3.5 w-3.5" />
                      Download Annotated Video
                    </button>
                  )}
                </div>
              </div>
            </div>
          </div>
        )}
      </main>
    </div>
  );
}
