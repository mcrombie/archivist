/**
 * Plain language: Open Archivist, check whether the configured manuscript is ready, and show either
 * the conversation screen or a startup message.
 *
 * Technical role: Load AppConfig once and own the startup project, stage, and notice state.
 * ConversationScreen owns the conversation; api/client.ts owns HTTP requests.
 */

import { getAppConfig } from "./api/client";
import type { AppConfig, Project } from "./api/client";
import { ConversationScreen } from "./conversation/ConversationScreen";
import { errorMessage } from "./shared/errors";
import { NoticeBanner } from "./shared/NoticeBanner";
import type { Notice } from "./shared/NoticeBanner";
import { ProgressStatusIndicator } from "./shared/ProgressStatusIndicator";
import { Library } from "lucide-react";
import { useEffect, useState } from "react";

type AppStage = "loading" | "unavailable" | "question";

function App() {
  const [activeProject, setActiveProject] = useState<Project | null>(null);
  const [appConfig, setAppConfig] = useState<AppConfig | null>(null);
  const [stage, setStage] = useState<AppStage>("loading");
  const [notice, setNotice] = useState<Notice>(null);

  useEffect(() => {
    getAppConfig()
      .then((config) => {
        const builtInProject = config.project;
        const ready = builtInProject
          && builtInProject.stats.searchable_chunks > 0
          && builtInProject.embedded
          && builtInProject.embedded_chunks === builtInProject.stats.searchable_chunks;

        if (!builtInProject || !ready) {
          setActiveProject(builtInProject ?? null);
          setStage("unavailable");
          setNotice({
            type: "error",
            text: "The local Cradle of the Empire corpus or its search index is unavailable."
          });
          return;
        }

        setAppConfig(config);
        setActiveProject(builtInProject);
        setStage("question");
      })
      .catch((error) => {
        setStage("unavailable");
        setNotice({ type: "error", text: errorMessage(error) });
      });
  }, []);

  return (
    <main className="library-shell">
      <div className="library-grain" />
      {stage !== "question" ? (
        <header className="app-header">
          <div className="brand-mark">
            <Library size={25} />
            <span>Archivist</span>
          </div>
        </header>
      ) : null}

      {notice ? <NoticeBanner notice={notice} onClose={() => setNotice(null)} /> : null}

      {stage === "loading" ? (
        <section className="welcome-stage">
          <ProgressStatusIndicator messages={["Opening Cradle of the Empire..."]} />
        </section>
      ) : null}

      {stage === "unavailable" ? (
        <section className="welcome-stage">
          <div className="manuscript-desk">
            <div className="desk-intro">
              <p className="kicker">Built-in manuscript</p>
              <h1>Cradle of the Empire is not ready.</h1>
              <p>Restore or rebuild the local corpus and Chroma search index, then reload Archivist.</p>
            </div>
          </div>
        </section>
      ) : null}

      {stage === "question" && activeProject && appConfig ? (
        <ConversationScreen config={appConfig} project={activeProject} setNotice={setNotice} />
      ) : null}
    </main>
  );
}

export default App;
