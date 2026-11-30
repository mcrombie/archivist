/**
 * Plain language: Display a dismissible message about something that succeeded, failed, or needs
 * the reader's attention.
 *
 * Technical role: Define the shared Notice type and render the appropriate live-region role.
 * The parent supplies the message and handles dismissal.
 */

import { AlertCircle, CheckCircle2, X } from "lucide-react";

export type Notice = { type: "error" | "success" | "info"; text: string } | null;

export function NoticeBanner({ notice, onClose }: { notice: Exclude<Notice, null>; onClose: () => void }) {
  const isError = notice.type === "error";
  return (
    <div
      className={`notice-banner ${notice.type}`}
      role={isError ? "alert" : "status"}
      aria-live={isError ? "assertive" : "polite"}
    >
      <span className="notice-symbol" aria-hidden="true">
        {isError ? <AlertCircle size={17} /> : <CheckCircle2 size={17} />}
      </span>
      <span>{notice.text}</span>
      <button className="notice-dismiss" type="button" aria-label="Dismiss notification" onClick={onClose}>
        <X size={16} />
      </button>
    </div>
  );
}
