export function Footer() {
  return (
    <footer className="border-t border-slate-200 bg-white">
      <div className="mx-auto flex max-w-[1540px] flex-col items-center justify-between gap-2 px-6 py-3.5 text-[11px] font-medium text-slate-500 sm:flex-row">
        <p>FlowTrack AI — People Detection, Tracking &amp; Bidirectional Counting</p>
        <p>YOLO11n + ByteTrack · Custom Hysteresis Crossing Engine · FastAPI + React</p>
      </div>
    </footer>
  );
}
