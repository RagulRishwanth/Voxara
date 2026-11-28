"use client";

import React, { useEffect, useRef, useState } from "react";
import {
  AlertCircle,
  CheckCircle2,
  Mic,
  Pause,
  Play,
  RotateCcw,
  Send,
  Square,
  Trash2,
  Upload,
} from "lucide-react";
import { formatDuration, getStoredUser } from "@/lib/auth";
import { Waveform } from "@/components/ui/Waveform";
import {
  backupKeyForAgent,
  clearAudioBackup,
  loadLatestAudioBackup,
  saveAudioBackup,
} from "@/lib/audioBackup";

export type RecorderState =
  | "ready"
  | "recording"
  | "paused"
  | "completed"
  | "processing"
  | "failed";

interface VoiceRecorderProps {
  customerName: string;
  customerId: string;
  meetingTitle: string;
  meetingNumberDisplay?: string | null;
  language: string;
  consentConfirmed: boolean;
  disabledReason?: string | null;
  onSubmitAudio: (
    blob: Blob,
    filename: string,
    durationSeconds: number,
    onProgress: (pct: number) => void
  ) => Promise<void>;
  onCancelSession?: () => Promise<void>;
}

function pickSupportedMimeType(): { mimeType: string; ext: string } | null {
  if (typeof window === "undefined" || typeof MediaRecorder === "undefined") {
    return null;
  }
  const candidates = [
    { mimeType: "audio/webm;codecs=opus", ext: ".webm" },
    { mimeType: "audio/webm", ext: ".webm" },
    { mimeType: "audio/mp4", ext: ".m4a" },
    { mimeType: "audio/ogg;codecs=opus", ext: ".ogg" },
    { mimeType: "audio/ogg", ext: ".ogg" },
  ];
  for (const c of candidates) {
    if (MediaRecorder.isTypeSupported(c.mimeType)) {
      return c;
    }
  }
  return { mimeType: "", ext: ".webm" };
}

export function VoiceRecorder({
  customerName,
  customerId,
  meetingTitle,
  meetingNumberDisplay,
  language,
  consentConfirmed,
  disabledReason,
  onSubmitAudio,
  onCancelSession,
}: VoiceRecorderProps) {
  const [state, setState] = useState<RecorderState>("ready");
  const [seconds, setSeconds] = useState(0);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [audioBlob, setAudioBlob] = useState<Blob | null>(null);
  const [audioFilename, setAudioFilename] = useState<string>("meeting.webm");
  const [audioUrl, setAudioUrl] = useState<string | null>(null);
  const [recoveredBackup, setRecoveredBackup] = useState(false);

  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const chunksRef = useRef<Blob[]>([]);
  const timerRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const secondsRef = useRef<number>(0);

  // Web Audio API visualizer refs
  const audioCtxRef = useRef<AudioContext | null>(null);
  const analyserRef = useRef<AnalyserNode | null>(null);
  const animFrameRef = useRef<number | null>(null);
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  // Recover unsent recording from IndexedDB scoped strictly to the signed-in advisor
  useEffect(() => {
    let mounted = true;
    const agentId = getStoredUser()?.id;
    if (!agentId) return;
    loadLatestAudioBackup(agentId).then((backup) => {
      if (!mounted || !backup) return;
      if (backup.blob && backup.blob.size > 0) {
        setAudioBlob(backup.blob);
        setAudioFilename(backup.filename);
        setSeconds(backup.durationSeconds || 0);
        secondsRef.current = backup.durationSeconds || 0;
        const url = URL.createObjectURL(backup.blob);
        setAudioUrl(url);
        setState("completed");
        setRecoveredBackup(true);
      }
    });
    return () => {
      mounted = false;
    };
  }, []);

  // Cleanup audio URL & microphone on unmount
  useEffect(() => {
    return () => {
      stopTimer();
      stopVisualizer();
      if (streamRef.current) {
        streamRef.current.getTracks().forEach((t) => t.stop());
      }
      if (audioUrl) {
        URL.revokeObjectURL(audioUrl);
      }
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const startTimer = () => {
    stopTimer();
    timerRef.current = setInterval(() => {
      secondsRef.current += 1;
      setSeconds(secondsRef.current);
    }, 1000);
  };

  const stopTimer = () => {
    if (timerRef.current) {
      clearInterval(timerRef.current);
      timerRef.current = null;
    }
  };

  const stopVisualizer = () => {
    if (animFrameRef.current) {
      cancelAnimationFrame(animFrameRef.current);
      animFrameRef.current = null;
    }
    if (audioCtxRef.current) {
      audioCtxRef.current.close().catch(() => {});
      audioCtxRef.current = null;
    }
    analyserRef.current = null;
  };

  const startVisualizer = (stream: MediaStream) => {
    try {
      const AudioCtx = window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
      const ctx = new AudioCtx();
      if (ctx.state === "suspended") {
        ctx.resume().catch(() => {});
      }
      const source = ctx.createMediaStreamSource(stream);
      const analyser = ctx.createAnalyser();
      analyser.fftSize = 64;
      source.connect(analyser);
      audioCtxRef.current = ctx;
      analyserRef.current = analyser;

      const bufferLength = analyser.frequencyBinCount;
      const dataArray = new Uint8Array(bufferLength);

      // Resolve Voxara tokens once so the canvas follows the active theme
      const rootStyle = getComputedStyle(document.documentElement);
      const waveStart = rootStyle.getPropertyValue("--vx-wave-a").trim() || "#9ADBFB";
      const waveEnd = rootStyle.getPropertyValue("--vx-accent").trim() || "#2C88D9";
      const pausedColor = rootStyle.getPropertyValue("--vx-muted").trim() || "#6B7B93";

      const draw = () => {
        if (!analyserRef.current) return;
        // Schedule next frame BEFORE checking canvasRef, because <canvas> mounts
        // on the React render immediately after setState("recording").
        animFrameRef.current = requestAnimationFrame(draw);

        const canvas = canvasRef.current;
        if (!canvas) return;
        const c2d = canvas.getContext("2d");
        if (!c2d) return;

        const isPaused = mediaRecorderRef.current?.state === "paused";
        if (!isPaused) {
          analyserRef.current.getByteFrequencyData(dataArray);
        }

        const { width, height } = canvas;
        c2d.clearRect(0, 0, width, height);

        // Voxara waveform: 4px bars with 4px gaps, driven by the live audio level
        const barWidth = 4;
        const gap = 4;
        const bars = Math.floor((width + gap) / (barWidth + gap));
        const offset = (width - (bars * barWidth + (bars - 1) * gap)) / 2;

        for (let i = 0; i < bars; i++) {
          const val = isPaused ? 0 : dataArray[i % bufferLength] / 255;
          const barHeight = Math.max(8, val * (height - 8));
          const x = offset + i * (barWidth + gap);
          const y = (height - barHeight) / 2;

          if (isPaused) {
            c2d.fillStyle = pausedColor;
          } else {
            const grad = c2d.createLinearGradient(0, y, 0, y + barHeight);
            grad.addColorStop(0, waveStart);
            grad.addColorStop(1, waveEnd);
            c2d.fillStyle = grad;
          }
          c2d.beginPath();
          c2d.roundRect(x, y, barWidth, barHeight, 4);
          c2d.fill();
        }
      };
      animFrameRef.current = requestAnimationFrame(draw);
    } catch {
      // Visualizer is progressive enhancement; never block recording
    }
  };

  const startRecording = async () => {
    setError(null);
    if (!consentConfirmed) {
      setError("Please obtain and confirm explicit customer recording consent before starting.");
      return;
    }
    if (disabledReason) {
      setError(disabledReason);
      return;
    }
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      setError(
        "Microphone recording is not supported in this browser context. Use HTTPS / localhost or upload an audio file below."
      );
      return;
    }

    const format = pickSupportedMimeType();
    if (!format) {
      setError("Your browser does not support MediaRecorder audio capture. You can upload an audio file instead.");
      return;
    }

    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: {
          echoCancellation: true,
          noiseSuppression: true,
          autoGainControl: true,
        },
      });
      streamRef.current = stream;
      chunksRef.current = [];

      const recorder = format.mimeType
        ? new MediaRecorder(stream, { mimeType: format.mimeType })
        : new MediaRecorder(stream);

      recorder.ondataavailable = (event) => {
        if (event.data && event.data.size > 0) {
          chunksRef.current.push(event.data);
        }
      };

      recorder.onerror = () => {
        stopTimer();
        stopVisualizer();
        setState("failed");
        setError("Recording was interrupted by the browser or microphone hardware.");
      };

      recorder.onstop = async () => {
        stopTimer();
        stopVisualizer();
        if (streamRef.current) {
          streamRef.current.getTracks().forEach((t) => t.stop());
          streamRef.current = null;
        }
        const finalMime = recorder.mimeType || format.mimeType || "audio/webm";
        const blob = new Blob(chunksRef.current, { type: finalMime });
        if (blob.size < 64) {
          setState("failed");
          setError("No audio was captured. Please verify your microphone and try again.");
          return;
        }
        const fname = `meeting_${Date.now()}${format.ext}`;
        if (audioUrl) URL.revokeObjectURL(audioUrl);
        const url = URL.createObjectURL(blob);
        setAudioBlob(blob);
        setAudioFilename(fname);
        setAudioUrl(url);
        setRecoveredBackup(false);
        setState("completed");

        // Preserve locally in IndexedDB scoped to this advisor profile
        const agentId = getStoredUser()?.id;
        await saveAudioBackup({
          key: backupKeyForAgent(agentId),
          blob,
          filename: fname,
          mimeType: finalMime,
          durationSeconds: secondsRef.current,
          customerId,
          title: meetingTitle,
          language,
          savedAt: new Date().toISOString(),
        });
      };

      mediaRecorderRef.current = recorder;
      secondsRef.current = 0;
      setSeconds(0);
      recorder.start(1000); // Emit chunks every second for reliability
      startTimer();
      startVisualizer(stream);
      setState("recording");
    } catch (err) {
      const domErr = err as DOMException;
      if (domErr?.name === "NotAllowedError" || domErr?.name === "PermissionDeniedError") {
        setError(
          "Microphone permission was denied. Please allow microphone access in your browser settings and try again."
        );
      } else if (domErr?.name === "NotFoundError") {
        setError("No microphone was detected on this device. Connect a mic or upload an audio file.");
      } else {
        setError(`Could not access microphone: ${domErr?.message || "Unknown error"}`);
      }
      setState("failed");
    }
  };

  const pauseRecording = () => {
    const rec = mediaRecorderRef.current;
    if (rec && rec.state === "recording") {
      rec.pause();
      stopTimer();
      setState("paused");
    }
  };

  const resumeRecording = () => {
    const rec = mediaRecorderRef.current;
    if (rec && rec.state === "paused") {
      rec.resume();
      startTimer();
      setState("recording");
    }
  };

  const stopRecording = () => {
    const rec = mediaRecorderRef.current;
    if (rec && (rec.state === "recording" || rec.state === "paused")) {
      rec.stop();
    }
  };

  const cancelRecording = async () => {
    stopTimer();
    stopVisualizer();
    const rec = mediaRecorderRef.current;
    if (rec && rec.state !== "inactive") {
      rec.onstop = null;
      rec.stop();
    }
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((t) => t.stop());
      streamRef.current = null;
    }
    if (audioUrl) {
      URL.revokeObjectURL(audioUrl);
      setAudioUrl(null);
    }
    chunksRef.current = [];
    setAudioBlob(null);
    secondsRef.current = 0;
    setSeconds(0);
    setRecoveredBackup(false);
    setError(null);
    setUploadProgress(0);
    await clearAudioBackup(getStoredUser()?.id);
    if (onCancelSession) {
      await onCancelSession();
    }
    setState("ready");
  };

  const handleFileUploadSelect = async (e: React.ChangeEvent<HTMLInputElement>) => {
    setError(null);
    const file = e.target.files?.[0];
    if (!file) return;
    if (!consentConfirmed) {
      setError("Please confirm customer consent before attaching a recording.");
      e.target.value = "";
      return;
    }
    if (disabledReason) {
      setError(disabledReason);
      e.target.value = "";
      return;
    }
    if (audioUrl) URL.revokeObjectURL(audioUrl);
    const url = URL.createObjectURL(file);
    setAudioBlob(file);
    setAudioFilename(file.name);
    setAudioUrl(url);
    setRecoveredBackup(false);

    // Measure audio duration from HTMLAudioElement metadata
    const probe = new Audio(url);
    probe.onloadedmetadata = async () => {
      const dur = Number.isFinite(probe.duration) ? Math.round(probe.duration) : 0;
      secondsRef.current = dur;
      setSeconds(dur);
      await saveAudioBackup({
        key: backupKeyForAgent(getStoredUser()?.id),
        blob: file,
        filename: file.name,
        mimeType: file.type || "audio/aac",
        durationSeconds: dur,
        customerId,
        title: meetingTitle,
        language,
        savedAt: new Date().toISOString(),
      });
    };
    setState("completed");
    e.target.value = "";
  };

  const handleSubmit = async () => {
    if (!audioBlob) return;
    if (!consentConfirmed) {
      setError("Customer recording consent must be checked before submitting.");
      return;
    }
    if (disabledReason) {
      setError(disabledReason);
      return;
    }
    setError(null);
    setUploadProgress(0);
    setState("processing");
    try {
      await onSubmitAudio(audioBlob, audioFilename, Math.max(1, seconds), (pct) => {
        setUploadProgress(pct);
      });
      await clearAudioBackup(getStoredUser()?.id);
    } catch (err) {
      // Preserve local audioBlob and IndexedDB backup on failure!
      setError(
        err instanceof Error
          ? `${err.message} Your recording has been safely preserved locally — tap Retry Upload.`
          : "Upload failed. Your recording has been safely preserved locally — tap Retry Upload."
      );
      setState("failed");
    }
  };

  const isMicActive = state === "recording";
  const canStart = consentConfirmed && !disabledReason;

  return (
    <div className="rounded-2xl bg-card border border-line shadow-sm overflow-hidden">
      {/* Live Microphone Status Banner */}
      <div
        className={`px-4 py-3 flex items-center justify-between border-b transition-colors ${
          isMicActive
            ? "bg-rose-50 dark:bg-rose-950/50 border-rose-200 dark:border-rose-900"
            : state === "paused"
            ? "bg-amber-50 dark:bg-amber-950/40 border-amber-200 dark:border-amber-900"
            : "bg-surface border-line"
        }`}
      >
        <div className="flex items-center gap-2.5 min-w-0">
          <span
            className={`h-2.5 w-2.5 rounded-full shrink-0 ${
              isMicActive
                ? "bg-rose-500 animate-pulse"
                : state === "paused"
                ? "bg-amber-500"
                : state === "completed"
                ? "bg-emerald-500"
                : "bg-slate-400"
            }`}
          />
          <div className="min-w-0">
            <p className="text-xs font-bold uppercase tracking-wider text-ink">
              {state === "ready" && "Ready to Record"}
              {state === "recording" && "Microphone Active — Recording"}
              {state === "paused" && "Recording Paused"}
              {state === "completed" && "Recording Captured — Ready to Analyse"}
              {state === "processing" && "Uploading & Starting AI Pipeline..."}
              {state === "failed" && "Action Required — Recording Preserved"}
            </p>
            <p className="text-xs text-muted truncate">
              {customerName || "Select a customer"}
              {meetingNumberDisplay ? ` — Meeting ${meetingNumberDisplay}` : ""} • {meetingTitle || "Untitled meeting"}
            </p>
          </div>
        </div>
        <div className="font-mono text-lg font-bold tabular-nums text-ink shrink-0 pl-2">
          {formatDuration(seconds)}
        </div>
      </div>

      <div className="p-5 sm:p-6 flex flex-col items-center text-center space-y-5">
        {recoveredBackup && (
          <div className="w-full rounded-xl bg-indigo-50 dark:bg-indigo-950/40 border border-line px-3.5 py-2.5 text-left text-xs text-indigo-800 dark:text-indigo-200">
            <strong>Unsent recording restored:</strong> Your previous recording was recovered safely from local device storage.
          </div>
        )}

        {error && (
          <div className="w-full flex items-start gap-2.5 rounded-xl bg-rose-50 dark:bg-rose-950/50 border border-rose-200 dark:border-rose-800 px-3.5 py-3 text-left text-xs font-medium text-rose-700 dark:text-rose-300">
            <AlertCircle className="h-4 w-4 shrink-0 mt-0.5" />
            <span>{error}</span>
          </div>
        )}

        {/* Audio Visualizer Canvas */}
        <div className="w-full max-w-md h-16 rounded-2xl bg-surface border border-line flex items-center justify-center px-3 overflow-hidden">
          {state === "recording" || state === "paused" ? (
            <canvas ref={canvasRef} width={360} height={56} className="w-full h-14" />
          ) : state === "completed" && audioUrl ? (
            <div className="w-full px-1">
              <audio src={audioUrl} controls className="w-full h-10" />
            </div>
          ) : canStart ? (
            <Waveform bars={28} maxHeight={30} level={0} className="opacity-60" />
          ) : (
            <p className="text-xs text-muted">
              Select a customer, add a meeting title, and confirm consent to enable recording
            </p>
          )}
        </div>

        {/* Central Controls by State */}
        {(state === "ready" || (state === "failed" && !audioBlob)) && (
          <div className="flex flex-col items-center gap-4 w-full">
            <button
              type="button"
              onClick={startRecording}
              disabled={!canStart}
              aria-label="Start Recording"
              className={`relative flex h-24 w-24 items-center justify-center rounded-full text-white shadow-xl transition-all active:scale-95 ${
                canStart
                  ? "btn-brand  cursor-pointer"
                  : "bg-line text-muted cursor-not-allowed shadow-none"
              }`}
            >
              <Mic className="h-10 w-10" />
            </button>
            <p className="text-xs font-medium text-muted">
              Supports short & long consultations (Sarvam Saaras v4 Sync + Batch)
            </p>

            {/* Upload Pre-recorded Audio Alternative */}
            <div className="w-full pt-3 border-t border-line/80 flex flex-col items-center">
              <input
                ref={fileInputRef}
                type="file"
                accept="audio/*,.aac,.m4a,.mp3,.wav,.webm,.ogg,.opus"
                onChange={handleFileUploadSelect}
                className="hidden"
              />
              <button
                type="button"
                disabled={!canStart}
                onClick={() => fileInputRef.current?.click()}
                className="inline-flex items-center gap-2 rounded-xl border border-line px-4 py-2.5 text-xs font-semibold text-ink hover:bg-tint disabled:opacity-50"
              >
                <Upload className="h-4 w-4 text-accent" />
                <span>Or Upload Audio Recording (.aac, .mp3, .wav, .m4a, .webm)</span>
              </button>
            </div>
          </div>
        )}

        {(state === "recording" || state === "paused") && (
          <div className="flex flex-col items-center gap-5 w-full">
            {/* Active Visual Ring */}
            <div className="relative flex items-center justify-center">
              {state === "recording" && (
                <span className="absolute h-24 w-24 rounded-full bg-rose-500/30 animate-mic-pulse" />
              )}
              <button
                type="button"
                onClick={stopRecording}
                aria-label="Stop Recording"
                className="relative flex h-24 w-24 items-center justify-center rounded-full bg-rose-600 hover:bg-rose-500 text-white shadow-xl shadow-rose-600/30 transition-transform active:scale-95"
              >
                <Square className="h-8 w-8 fill-white" />
              </button>
            </div>

            <div className="flex items-center justify-center gap-3 w-full max-w-sm">
              {state === "recording" ? (
                <button
                  type="button"
                  onClick={pauseRecording}
                  className="flex-1 h-12 inline-flex items-center justify-center gap-2 rounded-xl border border-line bg-surface text-sm font-semibold text-ink hover:bg-tint"
                >
                  <Pause className="h-4 w-4" />
                  <span>Pause</span>
                </button>
              ) : (
                <button
                  type="button"
                  onClick={resumeRecording}
                  className="flex-1 h-12 inline-flex items-center justify-center gap-2 rounded-xl btn-brand text-white text-sm font-semibold"
                >
                  <Play className="h-4 w-4 fill-white" />
                  <span>Resume</span>
                </button>
              )}

              <button
                type="button"
                onClick={cancelRecording}
                className="h-12 px-4 inline-flex items-center justify-center gap-1.5 rounded-xl border border-rose-200 dark:border-rose-900 bg-rose-50 dark:bg-rose-950/40 text-sm font-semibold text-rose-700 dark:text-rose-300 hover:bg-rose-100"
              >
                <Trash2 className="h-4 w-4" />
                <span>Cancel</span>
              </button>
            </div>
          </div>
        )}

        {(state === "completed" || (state === "failed" && audioBlob)) && (
          <div className="w-full space-y-4">
            <div className="flex items-center justify-center gap-2 text-xs font-medium text-emerald-700 dark:text-emerald-400">
              <CheckCircle2 className="h-4 w-4" />
              <span>
                {audioFilename} ({audioBlob ? `${(audioBlob.size / 1024).toFixed(1)} KB` : "0 KB"})
              </span>
            </div>

            <div className="flex flex-col sm:flex-row gap-3">
              <button
                type="button"
                onClick={cancelRecording}
                className="sm:w-40 h-12 inline-flex items-center justify-center gap-2 rounded-xl border border-line text-sm font-semibold text-ink hover:bg-tint"
              >
                <RotateCcw className="h-4 w-4" />
                <span>Discard</span>
              </button>
              <button
                type="button"
                onClick={handleSubmit}
                className="flex-1 h-12 inline-flex items-center justify-center gap-2 rounded-xl btn-brand text-white text-sm font-semibold shadow-md hover:opacity-95"
              >
                <Send className="h-4 w-4" />
                <span>{state === "failed" ? "Retry Upload & AI Analysis" : "Submit & Analyse Meeting"}</span>
              </button>
            </div>
          </div>
        )}

        {state === "processing" && (
          <div className="w-full max-w-sm py-4 flex flex-col items-center gap-3">
            <div className="h-10 w-10 rounded-full border-4 border-accent border-t-accent animate-spin" />
            <p className="text-sm font-semibold text-ink">
              Uploading audio securely... {uploadProgress}%
            </p>
            <div className="w-full h-2 rounded-full bg-line overflow-hidden">
              <div
                className="h-full bg-accent transition-all duration-200"
                style={{ width: `${Math.max(8, uploadProgress)}%` }}
              />
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
