import { useEffect } from 'react';
import { ActionsCard } from './components/ActionsCard';
import { AttributesCard } from './components/AttributesCard';
import { LeftSheet } from './components/LeftSheet';
import { ModeSwitch } from './components/ModeSwitch';
import { ReferenceView } from './components/ReferenceView';
import { StatusLine } from './components/StatusLine';
import { StepNav } from './components/StepNav';
import { ToolsCard } from './components/ToolsCard';
import { installDebugHelpers } from './debug';
import { TutorProvider, useTutor } from './state/TutorContext';
import { useKeyboardShortcuts } from './state/useKeyboardShortcuts';

function Layout() {
  const { dispatch, getState } = useTutor();
  useKeyboardShortcuts(dispatch);
  useEffect(() => installDebugHelpers(getState), [getState]);

  return (
    <div className="app">
      <div className="col">
        <LeftSheet />
      </div>
      <div className="col">
        <ReferenceView />
      </div>
      <aside className="panel" aria-label="Controls">
        <ModeSwitch />
        <ToolsCard />
        <AttributesCard />
        <ActionsCard />
        <StatusLine />
      </aside>
      <StepNav />
    </div>
  );
}

export default function App() {
  return (
    <TutorProvider>
      <Layout />
    </TutorProvider>
  );
}
