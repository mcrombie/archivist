/**
 * Plain language: Replace the opening invitation with a short reminder when a conversation
 * is already under way.
 *
 * Technical role: Render the project name and an anchor to the conversation thread.
 * It does not reset the thread or send a question.
 */

import { MessageCircle } from "lucide-react";

export function ActiveConversationBanner({
  projectName
}: {
  projectName: string;
}) {
  return (
    <div className="chat-open-summary">
      <p className="chat-kicker">Conversation in progress</p>
      <h1 id="question-page-title">Your thread is open.</h1>
      <p>
        Continue below with <cite>{projectName}</cite>, or use Start new conversation above
        to begin again.
      </p>
      <a href="#conversation-thread-start">
        <MessageCircle size={15} aria-hidden="true" />
        Continue conversation
      </a>
    </div>
  );
}
