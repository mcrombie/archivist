/**
 * Plain language: Provide the shared slide-out dialog used by the two cost views.
 *
 * Technical role: Synchronize a native dialog with the open prop, focus its close button,
 * and forward escape, backdrop, and close actions to the parent.
 */

import { X } from "lucide-react";
import { useEffect, useRef } from "react";
import type { ReactNode } from "react";

// The modal side sheet shared by the reader's cost summary and the local ledger.
export function CostSheet({
  id,
  open,
  eyebrow,
  title,
  closeLabel,
  describedBy,
  onClose,
  children
}: {
  id: string;
  open: boolean;
  eyebrow: string;
  title: string;
  closeLabel: string;
  describedBy: string;
  onClose: () => void;
  children: ReactNode;
}) {
  const dialogRef = useRef<HTMLDialogElement>(null);
  const closeButtonRef = useRef<HTMLButtonElement>(null);
  const titleId = `${id}-title`;

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;
    if (open && !dialog.open) {
      dialog.showModal();
      window.requestAnimationFrame(() => closeButtonRef.current?.focus());
    } else if (!open && dialog.open) {
      dialog.close();
    }
  }, [open]);

  return (
    <dialog
      ref={dialogRef}
      id={id}
      className="cost-ledger-dialog"
      aria-labelledby={titleId}
      aria-describedby={describedBy}
      onCancel={(event) => {
        event.preventDefault();
        onClose();
      }}
      onClose={onClose}
      onClick={(event) => {
        if (event.target === event.currentTarget) onClose();
      }}
    >
      <div className="cost-ledger-drawer">
        <header className="cost-ledger-header">
          <div>
            <span>{eyebrow}</span>
            <h2 id={titleId}>{title}</h2>
          </div>
          <button ref={closeButtonRef} type="button" aria-label={closeLabel} onClick={onClose}>
            <X size={18} />
          </button>
        </header>
        <div className="cost-ledger-content">{children}</div>
      </div>
    </dialog>
  );
}
