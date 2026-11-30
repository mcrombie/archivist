/**
 * Plain language: Show a short sequence of waiting messages while an operation is in progress.
 *
 * Technical role: Advance through the supplied messages on a timer, reset when they change,
 * and clear the timer when the component unmounts.
 */

import { useEffect, useState } from "react";

export function ProgressStatusIndicator({ messages }: { messages: string[] }) {
  const [messageIndex, setMessageIndex] = useState(0);

  useEffect(() => {
    setMessageIndex(0);
    if (messages.length < 2) return;

    const interval = window.setInterval(() => {
      setMessageIndex((current) => Math.min(current + 1, messages.length - 1));
    }, 2400);

    return () => window.clearInterval(interval);
  }, [messages]);

  return (
    <div className="process-status" role="status" aria-live="polite">
      <span className="process-pulse" aria-hidden="true" />
      <span className="sr-only">{messages[0]}</span>
      <span aria-hidden="true">{messages[messageIndex]}</span>
    </div>
  );
}
