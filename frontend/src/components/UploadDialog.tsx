import { useEffect, useRef, useState } from "react";
import { Check, ImagePlus, LoaderCircle, Upload, X } from "lucide-react";
import { uploadFrame, validateUpload } from "../api";
import type { FrameRecord } from "../types";

interface Props {
  onClose: () => void;
  onUploaded: (frame: FrameRecord) => void;
  modelReady: boolean;
}

export function UploadDialog({ onClose, onUploaded, modelReady }: Props) {
  const dialog = useRef<HTMLDialogElement>(null);
  const fileInput = useRef<HTMLInputElement>(null);
  const controller = useRef<AbortController | null>(null);
  const [file, setFile] = useState<File | null>(null);
  const [deviceId, setDeviceId] = useState("desk-test");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [dragging, setDragging] = useState(false);

  useEffect(() => {
    const element = dialog.current;
    const previous = document.activeElement;
    element?.showModal();
    return () => {
      controller.current?.abort();
      element?.close();
      if (previous instanceof HTMLElement) previous.focus();
    };
  }, []);

  function choose(next: File | undefined) {
    if (!next) return;
    const validation = validateUpload(next, deviceId);
    setError(validation);
    setFile(validation ? null : next);
  }

  async function submit(event: React.SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!file || busy) return;
    const validation = validateUpload(file, deviceId);
    if (validation) {
      setError(validation);
      return;
    }
    setBusy(true);
    setError(null);
    controller.current = new AbortController();
    try {
      const frame = await uploadFrame(
        file,
        deviceId,
        controller.current.signal,
      );
      onUploaded(frame);
      onClose();
    } catch (failure) {
      if (!controller.current.signal.aborted)
        setError(
          failure instanceof Error
            ? failure.message
            : "Upload failed. Try again.",
        );
    } finally {
      if (!controller.current.signal.aborted) setBusy(false);
    }
  }

  return (
    <dialog
      ref={dialog}
      className="upload-dialog"
      aria-labelledby="upload-title"
      onCancel={onClose}
      onClick={(event) => {
        if (event.target === dialog.current) onClose();
      }}
    >
      <form onSubmit={submit}>
        <div className="dialog-heading">
          <div>
            <span className="eyebrow">LOCAL STATION</span>
            <h2 id="upload-title">Upload a capture</h2>
          </div>
          <button
            type="button"
            className="icon-button"
            aria-label="Close upload"
            onClick={onClose}
          >
            <X size={20} />
          </button>
        </div>
        <p className="muted">
          Send a saved image through the same pipeline as a camera.
        </p>
        <div
          className={`drop-zone ${dragging ? "dragging" : ""}`}
          onDragOver={(event) => {
            event.preventDefault();
            setDragging(true);
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={(event) => {
            event.preventDefault();
            setDragging(false);
            if (!busy) choose(event.dataTransfer.files[0]);
          }}
        >
          {file ? (
            <Check size={30} />
          ) : (
            <ImagePlus size={30} strokeWidth={1.3} />
          )}
          <strong>{file ? file.name : "Drop your image here"}</strong>
          <span>
            {file
              ? `${(file.size / 1024).toFixed(0)} KB · ready to upload`
              : "JPEG, PNG, WebP or BMP · up to 8 MiB"}
          </span>
          <button
            type="button"
            className="button secondary small"
            disabled={busy}
            onClick={() => fileInput.current?.click()}
          >
            {file ? "Choose another image" : "Browse files"}
          </button>
          <input
            ref={fileInput}
            type="file"
            accept="image/jpeg,image/png,image/webp,image/bmp"
            className="sr-only"
            aria-label="Capture image"
            disabled={busy}
            onChange={(event) => choose(event.target.files?.[0])}
          />
        </div>
        <label className="field-label" htmlFor="device-id">
          Device ID
        </label>
        <input
          id="device-id"
          className="text-input"
          value={deviceId}
          maxLength={64}
          disabled={busy}
          onChange={(event) => setDeviceId(event.target.value)}
          autoComplete="off"
          required
        />
        <p className="field-help">
          Identifies the camera or test source for this capture.
        </p>
        <div className="upload-note">
          <span className={`status-dot ${modelReady ? "lime" : "amber"}`} />
          <p>
            {modelReady
              ? "The connected model will analyse this image."
              : "Capture-only mode. Your image will be saved; detection requires a loaded model."}
          </p>
        </div>
        {error && (
          <p role="alert" className="form-error">
            {error}
          </p>
        )}
        <div className="dialog-actions">
          <button type="button" className="button secondary" onClick={onClose}>
            Cancel
          </button>
          <button
            type="submit"
            className="button primary"
            disabled={!file || busy}
          >
            {busy ? (
              <LoaderCircle className="spin" size={16} />
            ) : (
              <Upload size={16} />
            )}
            {busy ? "Uploading…" : "Upload capture"}
          </button>
        </div>
      </form>
    </dialog>
  );
}
