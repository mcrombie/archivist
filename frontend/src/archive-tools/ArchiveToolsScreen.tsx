/**
 * Plain language: Preserve the earlier screen for choosing manuscript viewing, questions, or
 * index work. These are project tools, not answer perspectives.
 *
 * Technical role: Display project readiness, request embedding, and invoke navigation callbacks.
 * This component is not mounted by today's App.
 */

import { embedProject } from "../api/client";
import type { Project } from "../api/client";
import { errorMessage } from "../shared/errors";
import type { Notice } from "../shared/NoticeBanner";
import { ProgressStatusIndicator } from "../shared/ProgressStatusIndicator";
import { EMBEDDING_STEPS } from "./processSteps";
import { BookOpen, FileSearch, ListTree, Loader2, Upload } from "lucide-react";
import { useState } from "react";

export function ArchiveToolsScreen({
  project,
  onViewer,
  onQuestion,
  onIndex,
  onProjectUpdated,
  setNotice
}: {
  project: Project;
  onViewer: () => void;
  onQuestion: () => void;
  onIndex: () => void;
  onProjectUpdated: (project: Project) => Promise<void>;
  setNotice: (notice: Notice) => void;
}) {
  const [buildingIndex, setBuildingIndex] = useState(false);
  const indexReady = project.embedded;

  async function buildSearchIndex() {
    setBuildingIndex(true);
    setNotice({ type: "info", text: "Building the search index." });
    try {
      const readyProject = await embedProject(project.id);
      await onProjectUpdated(readyProject);
      setNotice({ type: "success", text: "Search index built." });
    } catch (error) {
      setNotice({ type: "error", text: errorMessage(error) });
    } finally {
      setBuildingIndex(false);
    }
  }

  return (
    <section className="mode-stage">
      <div className="project-vellum">
        <p className="kicker">Manuscript processed</p>
        <h1>{project.name}</h1>
        <dl className="simple-stats">
          <div>
            <dt>Searchable chunks</dt>
            <dd>{project.stats.searchable_chunks}</dd>
          </div>
          <div>
            <dt>Existing index chunks</dt>
            <dd>{project.stats.existing_index_chunks}</dd>
          </div>
          <div>
            <dt>Search index</dt>
            <dd>{indexReady ? "Ready" : buildingIndex ? "Building..." : "Not built"}</dd>
          </div>
        </dl>
        {!indexReady ? (
          <div className="index-status-panel">
            <p>The manuscript was imported, but Q&A and Index Mode need a search index.</p>
            <button className="primary-button" onClick={buildSearchIndex} disabled={buildingIndex}>
              {buildingIndex ? <Loader2 size={17} className="spin" /> : <Upload size={17} />}
              Build Search Index
            </button>
            {buildingIndex ? <ProgressStatusIndicator messages={EMBEDDING_STEPS} /> : null}
          </div>
        ) : null}
      </div>

      <div className="mode-choice-grid">
        <button className="mode-choice" onClick={onViewer}>
          <BookOpen size={26} />
          <span>Manuscript Viewer</span>
          <small>Read the processed manuscript and inspect its paragraph locations.</small>
        </button>
        <button className="mode-choice" onClick={onQuestion} disabled={!indexReady}>
          <FileSearch size={26} />
          <span>Q&A Mode</span>
          <small>Ask questions and inspect cited manuscript passages.</small>
        </button>
        <button className="mode-choice" onClick={onIndex} disabled={!indexReady}>
          <ListTree size={26} />
          <span>Index Mode</span>
          <small>Draft index entries and compare against an existing index.</small>
        </button>
      </div>
    </section>
  );
}
