/**
 * Plain language: Give the manuscript viewer and index workspace a title and a way back
 * to the earlier project-tool chooser.
 *
 * Technical role: Render project/title/icon props and call the supplied navigation callback.
 * It does not select an answer perspective or perform requests.
 */

import type { Project } from "../api/client";
import { ArrowLeft } from "lucide-react";
import type { ReactNode } from "react";

export function ArchiveToolHeader({
  title,
  project,
  icon,
  onBack
}: {
  title: string;
  project: Project;
  icon: ReactNode;
  onBack: () => void;
}) {
  return (
    <header className="mode-header">
      <button className="ghost-button" onClick={onBack}>
        <ArrowLeft size={16} />
        Modes
      </button>
      <div>
        <p className="kicker">{project.name}</p>
        <h1>
          {icon}
          {title}
        </h1>
      </div>
    </header>
  );
}
