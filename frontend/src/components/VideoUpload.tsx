import { useRef, useState, type DragEvent } from "react";
import { FileVideo, Upload } from "lucide-react";
import type { HealthInfo } from "../types";

interface VideoUploadProps {
  health: HealthInfo | null;
  uploading: boolean;
  uploadProgress: number;
  onFileSelected: (file: File) => void;
}

export function VideoUpload({
  health,
  uploading,
  uploadProgress,
  onFileSelected,
}: VideoUploadProps) {
  const inputRef = useRef<HTMLInputElement | null>(null);
  const [dragging, setDragging] = useState(false);

  const maxMb = health?.max_file_size_mb ?? 200;
  const maxSeconds = health?.max_video_duration_seconds ?? 300;
  const maxDurationLabel =
    maxSeconds >= 60 && maxSeconds % 60 === 0
      ? `${Math.round(maxSeconds / 60)} min`
      : `${Math.round(maxSeconds)}s`;

  const handleDrop = (evt: DragEvent<HTMLDivElement>) => {
    evt.preventDefault();
    setDragging(false);
    if (uploading) return;
    const file = evt.dataTransfer.files?.[0];
    if (file) onFileSelected(file);
  };

  const handleBrowse = () => {
    if (!uploading) {
      inputRef.current?.click();
    }
  };

  return (
    <div className="glass-panel flex h-full min-h-[320px] flex-col items-center justify-center rounded-2xl p-4">
      <div
        onDragOver={(e) => {
          e.preventDefault();
          if (!uploading) setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={handleDrop}
        className={`flex w-full flex-1 flex-col items-center justify-center rounded-xl border-2 border-dashed px-5 py-7 text-center transition-all ${
          dragging
            ? "border-[#7C3AED] bg-violet-50/70"
            : "border-indigo-200 bg-[#F8F9FD] hover:border-[#8B5CF6] hover:bg-violet-50/35"
        }`}
      >
        <input
          ref={inputRef}
          type="file"
          accept=".mp4,video/mp4"
          className="hidden"
          onChange={(e) => {
            const file = e.target.files?.[0];
            if (file) onFileSelected(file);
            e.target.value = "";
          }}
        />

        <div className="mb-4 flex h-14 w-14 items-center justify-center rounded-2xl bg-gradient-to-br from-[#6D28D9] to-[#8B5CF6] text-white shadow-[0_8px_20px_rgba(124,58,237,0.3)]">
          {uploading ? (
            <FileVideo className="h-7 w-7 animate-pulse" />
          ) : (
            <Upload className="h-7 w-7" />
          )}
        </div>

        {uploading ? (
          <div className="w-full max-w-md space-y-3">
            <h2 className="text-base font-bold text-[#1E2952]">
              Uploading &amp; Validating Video... {uploadProgress}%
            </h2>
            <div className="h-2.5 w-full overflow-hidden rounded-full bg-indigo-100">
              <div
                className="h-full rounded-full bg-gradient-to-r from-[#6366F1] via-[#7C3AED] to-[#9333EA] transition-all duration-200"
                style={{ width: `${uploadProgress}%` }}
              />
            </div>
            <p className="text-xs font-medium text-slate-500">
              Verifying MP4 container, frame readability, and extracting first-frame preview
            </p>
          </div>
        ) : (
          <>
            <h2 className="text-lg font-extrabold tracking-tight text-[#1E2952]">
              Analyze People Movement with AI
            </h2>
            <p className="mt-1.5 max-w-md text-xs leading-relaxed text-slate-600">
              Drag and drop an MP4 video here or browse files to detect people, assign persistent
              ByteTrack IDs, and count bidirectional boundary crossings.
            </p>

            <button
              type="button"
              onClick={handleBrowse}
              className="mt-5 inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-[#6366F1] via-[#7C3AED] to-[#9333EA] px-6 py-2.5 text-xs font-bold text-white shadow-[0_6px_18px_rgba(124,58,237,0.32)] transition hover:brightness-110"
            >
              <Upload className="h-4 w-4" />
              Browse MP4 Video
            </button>

            <div className="mt-5 flex flex-wrap items-center justify-center gap-2 text-[11px] font-medium text-slate-600">
              <span className="rounded-full border border-indigo-100 bg-white px-3 py-0.5">
                Format: MP4
              </span>
              <span className="rounded-full border border-indigo-100 bg-white px-3 py-0.5">
                Max Size: {maxMb} MB
              </span>
              <span className="rounded-full border border-indigo-100 bg-white px-3 py-0.5">
                Max Duration: {maxDurationLabel}
              </span>
              <span className="rounded-full border border-indigo-100 bg-white px-3 py-0.5">
                720p+ Portrait &amp; Landscape
              </span>
            </div>
          </>
        )}
      </div>
    </div>
  );
}
